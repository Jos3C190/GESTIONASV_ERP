"""Más cajas en la casa matriz de Impor Repuestos y su historial de turnos (paso ``pos_history``).

* Dos cajas nuevas en Santa Rosa de Lima, cada una con su punto de venta fiscal: CAJA-02 «Caja de
  taller» (P003) y CAJA-03 «Caja de mayoreo» (P004), con su cajero.
* Los últimos días hábiles de esas cajas: apertura con el fondo, ventas del día, algún retiro menor,
  conteo ciego al final de la tarde (a veces con unos centavos de diferencia), aprobación del
  supervisor dejando el fondo y el depósito bancario del efectivo al día hábil siguiente. El último
  día queda sin depositar, como lo encuentra el supervisor por la mañana.
* Hoy, la caja de taller abierta con algunas ventas.

Todo pasa por la API con el reloj del día (``on_day``): la caja guarda la hora de la aplicación, así que
cada registro queda en su día. Una nueva corrida no duplica nada.
"""

from __future__ import annotations

import asyncio

from datetime import date, datetime, time, timedelta
from decimal import ROUND_CEILING, Decimal
from itertools import pairwise
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from seed.impor_repuestos_data import COMPANY_ID, HQ, POS_EXTRA_CASHIERS, POS_SUPERVISOR

TZ = ZoneInfo("America/El_Salvador")
OPENING_FLOAT = Decimal("75.00")
HISTORY_DAYS = 5
#: (código de caja, nombre, punto de venta fiscal, nombre del punto de venta).
REGISTERS = (
    ("CAJA-02", "Caja de taller", "P003", "Caja de taller"),
    ("CAJA-03", "Caja de mayoreo", "P004", "Caja de mayoreo"),
)
#: Repuestos que se venden en estas cajas (están en la vitrina de la tienda).
SKUS = (
    "FIL-ACE-001",
    "LUB-MOT-002",
    "MOT-BUJ-002",
    "FRE-PAS-002",
    "FIL-AIR-001",
    "LUB-MOT-004",
    "ACC-PLU-002",
    "FIL-CAB-001",
    "ELE-BOM-002",
    "LUB-TRA-001",
    "FIL-ACE-003",
    "MOT-BAN-001",
)
METHODS = ("cash", "card", "cash", "transfer")
SALE_TIMES = (time(9, 20), time(11, 5), time(14, 40))
#: Diferencias del conteo en centavos, por día y caja; casi siempre cuadra.
COUNT_DIFFERENCES = {(1, 0): Decimal("-0.25"), (3, 1): Decimal("0.10")}
#: Retiros menores (debajo del tope que pide supervisor), por día y caja.
CASH_OUTS = {
    (0, 0): (Decimal("8.50"), "Compra de agua purificada para el mostrador"),
    (2, 1): (Decimal("12.00"), "Pago de flete local de un pedido de mayoreo"),
    (4, 0): (Decimal("6.75"), "Compra de bolsas y cinta de embalaje"),
}
BILL_VALUES = tuple(Decimal(v) for v in ("100", "50", "20", "10", "5", "1"))
COIN_VALUES = tuple(Decimal(v) for v in ("0.25", "0.10", "0.05", "0.01"))
BANK = "Banco Agrícola"
ACCOUNT = "Cuenta corriente ****4521"
DUI_BASE = 5_903_100


def business_days(today: date, count: int) -> list[date]:
    """Los ``count`` días hábiles (lunes a sábado) anteriores a ``today``, del más viejo al más nuevo."""
    days: list[date] = []
    day = today
    while len(days) < count:
        day -= timedelta(days=1)
        if day.weekday() != 6:
            days.append(day)
    return sorted(days)


def denominations(amount: Decimal) -> list[dict[str, Any]]:
    """Billetes y monedas que suman ``amount``, de mayor a menor."""
    left = amount
    lines: list[dict[str, Any]] = []
    for form, values in (("bill", BILL_VALUES), ("coin", COIN_VALUES)):
        for value in values:
            quantity = int(left // value)
            if quantity:
                lines.append({"form": form, "denomination": str(value), "quantity": quantity})
                left -= value * quantity
    return lines


async def _point(runtime: Any, branch_id: UUID, code: str, name: str) -> UUID:
    rows = await runtime.rows(
        "SELECT p.id FROM fiscal_points_of_sale p JOIN fiscal_establishments e "
        "ON e.id = p.establishment_id WHERE p.company_id = :c AND e.branch_id = :b AND p.code = :p",
        c=COMPANY_ID,
        b=branch_id,
        p=code,
    )
    if rows:
        return UUID(str(rows[0].id))
    from app.application.fiscal import FiscalSettingsUseCases
    from app.infrastructure.db.session import session_scope
    from app.infrastructure.repositories.fiscal_repository import SqlAlchemyFiscalRepository

    [establishment] = await runtime.rows(
        "SELECT id FROM fiscal_establishments WHERE company_id = :c AND branch_id = :b",
        c=COMPANY_ID,
        b=branch_id,
    )
    async with session_scope() as session:
        fiscal = FiscalSettingsUseCases(SqlAlchemyFiscalRepository(session))
        await fiscal.create_point_of_sale(
            COMPANY_ID, establishment.id, code=code, name=name, actor_id=runtime.actor_id
        )
    runtime.report.add("points_of_sale")
    return await _point(runtime, branch_id, code, name)


async def _register(runtime: Any, branch_id: UUID, spec: tuple[str, str, str, str]) -> UUID:
    code, name, point_code, point_name = spec
    rows = await runtime.rows(
        "SELECT id FROM pos_registers WHERE company_id = :c AND code = :code",
        c=COMPANY_ID,
        code=code,
    )
    if rows:
        return UUID(str(rows[0].id))
    point = await _point(runtime, branch_id, point_code, point_name)
    created = await runtime.call(
        "POST",
        "/pos/registers",
        json={
            "point_of_sale_id": str(point),
            "code": code,
            "name": name,
            "opening_float": str(OPENING_FLOAT),
            "cash_out_approval_threshold": "40.00",
            "cash_drawer_limit": "600.00",
        },
    )
    runtime.report.add("registers")
    return UUID(str(created["id"]))


async def _complete_profiles(runtime: Any, users: list[Any]) -> None:
    """DUI ficticio y departamento de los cajeros nuevos, para que su expediente esté completo."""
    from seed.seed_impor_repuestos_profiles import POS_DEPARTMENT, dui

    for number, user in enumerate(users, start=1):
        await runtime.execute(
            "UPDATE employees SET document_id = COALESCE(document_id, :dui), "
            "department_id = COALESCE(department_id, (SELECT id FROM departments "
            "WHERE company_id = :c AND name = :d)) WHERE company_id = :c AND user_id = :u",
            dui=dui(DUI_BASE + number * 7_919),
            c=COMPANY_ID,
            d=POS_DEPARTMENT,
            u=user.id,
        )


class _Cart:
    """Productos y unidad de venta, para armar los carritos."""

    def __init__(self, products: dict[str, int], unit_id: int) -> None:
        self.products = products
        self.unit_id = unit_id

    def lines(self, seed: int) -> list[dict[str, Any]]:
        first = SKUS[seed % len(SKUS)]
        lines = [{"product_id": self.products[first], "unit_id": self.unit_id, "quantity": "1"}]
        if seed % 3 == 0:
            second = SKUS[(seed * 5 + 3) % len(SKUS)]
            if second != first:
                lines.append(
                    {"product_id": self.products[second], "unit_id": self.unit_id, "quantity": "1"}
                )
        return lines


async def _sell(
    runtime: Any, cashier: Any, cart: list[dict[str, Any]], method: str, key: str, reference: str
) -> dict[str, Any]:
    from seed.seed_impor_repuestos_pos import _as_user

    preview = await _as_user(runtime, cashier, "POST", "/pos/sales/preview", json={"lines": cart})
    total = Decimal(str(preview["total"]))
    payment: dict[str, Any] = {"method": method, "amount": str(total)}
    if method == "cash":
        payment["amount"] = str((total / 5).to_integral_value(rounding=ROUND_CEILING) * 5)
    elif method == "card":
        payment |= {"reference": reference, "card_last4": "7310"}
    else:
        payment["reference"] = reference
    sale = await _as_user(
        runtime,
        cashier,
        "POST",
        "/pos/sales",
        json={
            "lines": cart,
            "payments": [payment],
            "notes": "Venta de mostrador.",
            "idempotency_key": key,
        },
    )
    runtime.report.add("pos_sales")
    await runtime.process_queue()
    # El servicio DTE admite 120 peticiones por minuto; cada venta usa varias.
    await asyncio.sleep(2)
    return sale


async def _shift_for(runtime: Any, register_id: UUID, day: date) -> Any:
    rows = await runtime.rows(
        "SELECT id, status FROM pos_shifts WHERE company_id = :c AND register_id = :r "
        "AND (opened_at AT TIME ZONE 'America/El_Salvador')::date = :d",
        c=COMPANY_ID,
        r=register_id,
        d=day,
    )
    return rows[0] if rows else None


async def _open(runtime: Any, cashier: Any, register_id: UUID, key: str) -> UUID:
    from seed.seed_impor_repuestos_pos import _as_user

    shift = await _as_user(
        runtime,
        cashier,
        "POST",
        "/pos/shifts",
        json={
            "register_id": str(register_id),
            "denominations": denominations(OPENING_FLOAT),
            "notes": "Apertura con el fondo de caja.",
            "idempotency_key": key,
        },
    )
    runtime.report.add("pos_shifts")
    return UUID(str(shift["id"]))


async def _past_shift(
    runtime: Any,
    *,
    cashier: Any,
    supervisor: Any,
    register_id: UUID,
    register_code: str,
    day: date,
    day_index: int,
    register_index: int,
    cart: _Cart,
) -> UUID | None:
    """Un turno completo de un día pasado; devuelve el turno si quedó cerrado."""
    from seed.seed_grupo_lorena_sales import on_day
    from seed.seed_impor_repuestos_pos import _as_user

    tag = f"{register_code.lower()}-{day:%Y%m%d}"
    existing = await _shift_for(runtime, register_id, day)
    if existing is not None and existing.status == "closed":
        return UUID(str(existing.id))
    if existing is None:
        with on_day(day, time(8)):
            shift_id = await _open(runtime, cashier, register_id, f"irpos-shift-{tag}")
    else:
        shift_id = UUID(str(existing.id))

    for number, at in enumerate(SALE_TIMES, start=1):
        seed = day.toordinal() * 7 + register_index * 3 + number
        method = METHODS[(seed + register_index) % len(METHODS)]
        if number == 1:
            method = "cash"  # siempre hay efectivo para dejar el fondo
        with on_day(day, at):
            await _sell(
                runtime,
                cashier,
                cart.lines(seed),
                method,
                f"irpos-sale-{tag}-{number:02d}",
                f"{'AUT' if method == 'card' else 'TRF-SRL-'}{day:%m%d}{register_index}{number}",
            )

    cash_out = CASH_OUTS.get((day_index, register_index))
    if cash_out is not None:
        amount, reason = cash_out
        with on_day(day, time(12, 30)):
            await _as_user(
                runtime,
                cashier,
                "POST",
                f"/pos/shifts/{shift_id}/movements",
                json={
                    "kind": "cash_out",
                    "amount": str(amount),
                    "reason": reason,
                    "idempotency_key": f"irpos-out-{tag}",
                },
            )

    detail = await _as_user(runtime, supervisor, "GET", f"/pos/shifts/{shift_id}")
    shift = detail["shift"]
    if shift["status"] == "open":
        totals = {key: Decimal(str(value)) for key, value in detail["totals"].items()}
        difference = COUNT_DIFFERENCES.get((day_index, register_index), Decimal("0"))
        counted = totals["expected_cash"] + difference
        with on_day(day, time(17, 30)):
            shift = await _as_user(
                runtime,
                cashier,
                "POST",
                f"/pos/shifts/{shift_id}/count",
                json={
                    "expected_version": shift["version"],
                    "denominations": denominations(counted),
                    "declared_card": str(totals["expected_card"]),
                    "declared_transfer": str(totals["expected_transfer"]),
                    "notes": "Cierre del día.",
                },
            )
        detail = await _as_user(runtime, supervisor, "GET", f"/pos/shifts/{shift_id}")
        shift = detail["shift"]
    if shift["status"] == "counted":
        difference = Decimal(str(shift["cash_difference"] or "0"))
        notes = (
            "Cuadra con lo esperado."
            if difference == 0
            else f"Diferencia de ${abs(difference):.2f} revisada con el cajero: cambio mal entregado."
        )
        with on_day(day, time(17, 45)):
            await _as_user(
                runtime,
                supervisor,
                "POST",
                f"/pos/shifts/{shift_id}/approve",
                json={
                    "expected_version": shift["version"],
                    "retained_float": str(OPENING_FLOAT),
                    "notes": notes,
                },
            )
        runtime.report.add("pos_closed_shifts")
    return shift_id


async def _deposit(
    runtime: Any, supervisor: Any, branch_id: UUID, day: date, on: date, shift_ids: list[UUID]
) -> None:
    """Depósito del efectivo de ``day``, hecho el día hábil ``on``."""
    from seed.seed_grupo_lorena_sales import on_day
    from seed.seed_impor_repuestos_pos import _as_user

    slip = f"BA-{day:%Y%m%d}"
    if await runtime.rows(
        "SELECT 1 FROM pos_deposits WHERE company_id = :c AND slip_number = :s",
        c=COMPANY_ID,
        s=slip,
    ):
        return
    rows = await runtime.rows(
        "SELECT COALESCE(sum(cash_to_deposit), 0) AS amount FROM pos_shifts "
        "WHERE id = ANY(:ids) AND cash_to_deposit > 0",
        ids=shift_ids,
    )
    amount = Decimal(str(rows[0].amount))
    depositable = [
        UUID(str(row.id))
        for row in await runtime.rows(
            "SELECT id FROM pos_shifts WHERE id = ANY(:ids) AND cash_to_deposit > 0", ids=shift_ids
        )
    ]
    if not depositable:
        return
    with on_day(on, time(9, 15)):
        await _as_user(
            runtime,
            supervisor,
            "POST",
            "/pos/deposits",
            json={
                "branch_id": str(branch_id),
                "shift_ids": [str(item) for item in depositable],
                "deposited_on": on.isoformat(),
                "bank_name": BANK,
                "account_reference": ACCOUNT,
                "slip_number": slip,
                "deposited_amount": str(amount),
                "notes": f"Efectivo de las cajas del {day:%d/%m/%Y}.",
                "idempotency_key": f"irpos-deposit-{day:%Y%m%d}",
            },
        )
    runtime.report.add("pos_deposits")


async def _today(runtime: Any, cashier: Any, register_id: UUID, cart: _Cart, today: date) -> None:
    """La caja de taller abierta hoy con algunas ventas."""
    tag = f"caja-02-{today:%Y%m%d}"
    open_rows = await runtime.rows(
        "SELECT id FROM pos_shifts WHERE company_id = :c AND register_id = :r AND status = 'open'",
        c=COMPANY_ID,
        r=register_id,
    )
    if not open_rows:
        await _open(runtime, cashier, register_id, f"irpos-shift-{tag}")
    for number, method in enumerate(("cash", "card"), start=1):
        await _sell(
            runtime,
            cashier,
            cart.lines(today.toordinal() + number),
            method,
            f"irpos-sale-{tag}-{number:02d}",
            f"AUT{today:%m%d}{number:02d}",
        )


async def seed() -> bool:
    from app.infrastructure.db.session import session_scope

    from seed.seed_grupo_lorena_sales import capture_queues
    from seed.seed_impor_repuestos import impor_runtime
    from seed.seed_impor_repuestos_pos import _pos_queue, ensure_person

    today = datetime.now(TZ).date()
    days = business_days(today, HISTORY_DAYS)
    async with impor_runtime() as runtime:
        [store] = await runtime.rows(
            "SELECT id FROM branches WHERE company_id = :c AND code = :code", c=COMPANY_ID, code=HQ
        )
        async with session_scope() as session:
            cashiers = [
                await ensure_person(session, person, store.id, runtime.actor_id)
                for person in POS_EXTRA_CASHIERS
            ]
            supervisor = await ensure_person(session, POS_SUPERVISOR, store.id, runtime.actor_id)
        await _complete_profiles(runtime, cashiers)
        registers = [await _register(runtime, store.id, spec) for spec in REGISTERS]
        products = {
            row.sku: row.id_product
            for row in await runtime.rows(
                "SELECT sku, id_product FROM products WHERE company_id = :c", c=COMPANY_ID
            )
        }
        [unit] = await runtime.rows(
            "SELECT id_unit FROM units WHERE owner_company_id IS NULL AND code = 'UNIT'"
        )
        cart = _Cart(products, unit.id_unit)
        with capture_queues(runtime), _pos_queue(runtime):
            closed_by_day: dict[date, list[UUID]] = {}
            for day_index, day in enumerate(days):
                for register_index, (register_id, spec) in enumerate(
                    zip(registers, REGISTERS, strict=True)
                ):
                    shift_id = await _past_shift(
                        runtime,
                        cashier=cashiers[register_index],
                        supervisor=supervisor,
                        register_id=register_id,
                        register_code=spec[0],
                        day=day,
                        day_index=day_index,
                        register_index=register_index,
                        cart=cart,
                    )
                    if shift_id is not None:
                        closed_by_day.setdefault(day, []).append(shift_id)
            # El efectivo de cada día se deposita el día hábil siguiente; el último queda pendiente.
            for day, following in pairwise(days):
                await _deposit(
                    runtime, supervisor, store.id, day, following, closed_by_day.get(day, [])
                )
            await _today(runtime, cashiers[0], registers[0], cart, today)
        print(f"[seed] Historial de cajas de Impor Repuestos: {dict(runtime.report.created)}")
    return True
