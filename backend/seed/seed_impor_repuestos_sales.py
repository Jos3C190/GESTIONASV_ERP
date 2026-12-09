"""Ventas de Impor Repuestos desde el mes anterior hasta ayer (paso ``sales`` de la demostración).

Cada día hábil (lunes a sábado) cada sucursal vende a consumidores finales de mostrador, a clientes
identificados y a talleres, flotas y lubricentros con cuenta. Cada venta se confirma (sale entregada
de la bodega de la sucursal), se autoriza si pasa el crédito, se factura en modo simulado (factura o
crédito fiscal según el cliente) y, si es de contado, se cobra el mismo día; las de crédito se cobran
al vencer, salvo las de un cliente que paga tarde, que quedan vencidas en la cartera.

El reloj se mueve a cada día como en la semilla de ventas V9b (``time-machine`` y
``X-DTE-Demo-Clock``), así que facturas, kardex, cobros, libros de IVA y análisis quedan con fechas
coherentes. Al final fija la meta de venta de cada sucursal para cada mes.

Cada pedido lleva ``Ref. IRVTA-…`` en sus notas: una nueva corrida lo encuentra y continúa.
"""

from __future__ import annotations

import asyncio
import random
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from seed.impor_repuestos_data import BRANCHES, COMPANY_ID, PARTS, PARTS_BY_SKU

TZ = ZoneInfo("America/El_Salvador")
REF = "IRVTA"
SEED = 20261209
D = Decimal

#: Clientes con cuenta de cada sucursal (además de su consumidor final).
BRANCH_CUSTOMERS: dict[str, tuple[str, ...]] = {
    "IR-SRL-01": ("CLI-IR-001", "CLI-IR-006"),
    "IR-USU-01": ("CLI-IR-004", "CLI-IR-008"),
    "IR-SM-01": ("CLI-IR-002", "CLI-IR-005", "CLI-IR-007"),
    "IR-LU-01": ("CLI-IR-003",),
}
#: Pedidos por día en cada sucursal (la casa matriz vende más).
ORDERS_PER_DAY: dict[str, tuple[int, ...]] = {
    "IR-SRL-01": (3, 4, 4, 5),
    "IR-USU-01": (2, 2, 3),
    "IR-SM-01": (2, 3, 3, 4),
    "IR-LU-01": (1, 2, 2),
}
#: Cliente que paga tarde: sus créditos quedan vencidos en la cartera.
LATE_PAYER = "CLI-IR-002"
#: Cantidad típica por línea según el tipo de repuesto.
QUANTITIES: dict[str, tuple[int, ...]] = {
    "Llantas": (1, 2, 2, 4),
    "Lubricantes y químicos": (1, 1, 2, 4, 5),
    "Motor": (1, 1, 2, 4),
}


def demo_days(today: date) -> list[date]:
    """Días hábiles desde el tercer día del mes anterior hasta ayer."""
    first = (today.replace(day=1) - timedelta(days=1)).replace(day=1) + timedelta(days=2)
    days = [first + timedelta(days=n) for n in range((today - first).days)]
    return [day for day in days if day.weekday() != 6]


@dataclass(frozen=True, slots=True)
class OrderPlan:
    ref: str
    day: date
    branch: str
    customer: str
    lines: tuple[tuple[str, D], ...]


@dataclass
class Stock:
    """Existencia disponible por (sucursal, SKU), descontada a medida que se planean ventas."""

    available: dict[tuple[str, str], D] = field(default_factory=dict)

    def take(self, branch: str, sku: str, quantity: D) -> D:
        have = self.available.get((branch, sku), D(0))
        # Se deja una reserva para la caja y la vitrina de los últimos días.
        usable = max(D(0), have - D(PARTS_BY_SKU[sku].pack) / 3)
        granted = min(quantity, usable.to_integral_value(rounding="ROUND_FLOOR"))
        if granted > 0:
            self.available[(branch, sku)] = have - granted
        return granted


def build_plan(days: list[date], stock: Stock, rng: random.Random) -> list[OrderPlan]:
    plans: list[OrderPlan] = []
    for day in days:
        for branch in BRANCHES:
            count = rng.choice(ORDERS_PER_DAY[branch.code])
            for number in range(1, count + 1):
                accounts = BRANCH_CUSTOMERS[branch.code]
                customer = f"CF-{branch.code}" if rng.random() < 0.55 else rng.choice(accounts)
                lines: list[tuple[str, D]] = []
                for part in rng.sample(PARTS, rng.choice((1, 1, 2, 2, 3))):
                    wanted = D(rng.choice(QUANTITIES.get(part.category, (1, 1, 2))))
                    granted = stock.take(branch.code, part.sku, wanted)
                    if granted > 0:
                        lines.append((part.sku, granted))
                if lines:
                    plans.append(
                        OrderPlan(
                            f"{REF}-{day:%Y%m%d}-{branch.code.removeprefix('IR-')}-{number:02d}",
                            day,
                            branch.code,
                            customer,
                            tuple(lines),
                        )
                    )
    return plans


class Sales:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self.branches: dict[str, UUID] = {}
        self.customers: dict[str, Any] = {}
        self.products: dict[str, int] = {}
        self.unit_id = 0
        #: Punto de venta P001 (mostrador) de cada sucursal; la casa matriz tiene también la caja P002.
        self.counters: dict[str, str] = {}

    async def load(self) -> None:
        rt = self.runtime
        self.branches = {
            row.code: row.id
            for row in await rt.rows(
                "SELECT id, code FROM branches WHERE company_id = :c", c=COMPANY_ID
            )
        }
        self.customers = {
            row.code: row
            for row in await rt.rows(
                "SELECT id, code, credit_days FROM sales_customers WHERE company_id = :c",
                c=COMPANY_ID,
            )
        }
        self.products = {
            row.sku: row.id_product
            for row in await rt.rows(
                "SELECT sku, id_product FROM products WHERE company_id = :c", c=COMPANY_ID
            )
        }
        [unit] = await rt.rows(
            "SELECT id_unit FROM units WHERE owner_company_id IS NULL AND code = 'UNIT'"
        )
        self.unit_id = unit.id_unit
        self.counters = {
            row.code: str(row.id)
            for row in await rt.rows(
                "SELECT b.code, p.id FROM fiscal_points_of_sale p "
                "JOIN fiscal_establishments e ON e.id = p.establishment_id "
                "JOIN branches b ON b.id = e.branch_id "
                "WHERE p.company_id = :c AND p.code = 'P001' AND p.is_active",
                c=COMPANY_ID,
            )
        }

    async def stock(self) -> Stock:
        rows = await self.runtime.rows(
            "SELECT b.code AS branch, p.sku, sum(hu.quantity_base) AS quantity "
            "FROM inventory_handling_units hu JOIN warehouses w ON w.id = hu.warehouse_id "
            "JOIN branches b ON b.id = w.branch_id "
            "JOIN inventory_items i ON i.id = hu.inventory_item_id "
            "JOIN products p ON p.id_product = i.product_id "
            "WHERE hu.company_id = :c AND hu.stock_status = 'available' AND hu.closed_at IS NULL "
            "AND NOT w.is_central GROUP BY b.code, p.sku",
            c=COMPANY_ID,
        )
        return Stock({(row.branch, row.sku): D(row.quantity) for row in rows})

    async def existing(self, ref: str) -> Any | None:
        rows = await self.runtime.rows(
            "SELECT id, status, customer_id FROM sales WHERE company_id = :c AND notes LIKE :r",
            c=COMPANY_ID,
            r=f"%Ref. {ref}%",
        )
        return rows[0] if rows else None

    async def document(self, sale_id: UUID) -> Any | None:
        rows = await self.runtime.rows(
            "SELECT id, status FROM sales_fiscal_documents WHERE sale_id = :s "
            "AND document_type IN ('01', '03') AND superseded_by_id IS NULL "
            "AND status NOT IN ('failed', 'rejected', 'invalidated')",
            s=sale_id,
        )
        return rows[0] if rows else None

    async def run(self, plan: OrderPlan) -> None:  # noqa: C901 - el flujo del pedido, paso a paso
        from seed.seed_grupo_lorena_sales import ApiError

        rt = self.runtime
        customer = self.customers[plan.customer]
        found = await self.existing(plan.ref)
        if found is None:
            order = await rt.call(
                "POST",
                "/sales",
                json={
                    "branch_id": str(self.branches[plan.branch]),
                    "customer_id": str(customer.id),
                    "document_type": None,
                    "promised_date": plan.day.isoformat(),
                    "delivery_mode": "pickup",
                    "notes": f"Venta de mostrador. Ref. {plan.ref}",
                    "lines": [
                        {
                            "product_id": self.products[sku],
                            "variant_id": None,
                            "unit_id": self.unit_id,
                            "quantity": str(quantity),
                        }
                        for sku, quantity in plan.lines
                    ],
                },
                headers={"Idempotency-Key": f"irvta-order-{plan.ref}"},
            )
            rt.report.add("orders")
        else:
            order = await rt.call("GET", f"/sales/{found.id}")
        if order["status"] == "draft":
            order = await rt.call(
                "POST", f"/sales/{order['id']}/confirm", json={"expected_version": order["version"]}
            )
        if order["status"] == "pending_authorization":
            order = await rt.call(
                "POST",
                f"/sales/{order['id']}/authorize",
                json={
                    "expected_version": order["version"],
                    "note": "Cliente con cuenta al día (demostración).",
                },
            )
        if order["status"] != "confirmed":
            raise ApiError(f"{plan.ref}: el pedido quedó en {order['status']}.")
        if await self.document(UUID(order["id"])) is None:
            invoice = {"point_of_sale_id": self.counters[plan.branch]}
            try:
                await rt.call("POST", f"/sales/{order['id']}/invoice", json=invoice)
            except ApiError as error:
                if "sales_credit_authorization_required" not in str(error):
                    raise
                current = await rt.call("GET", f"/sales/{order['id']}")
                await rt.call(
                    "POST",
                    f"/sales/{order['id']}/authorize-credit",
                    json={
                        "expected_version": current["version"],
                        "note": "Cliente con cuenta al día (demostración).",
                    },
                )
                await rt.call("POST", f"/sales/{order['id']}/invoice", json=invoice)
            rt.report.add("invoices")
        await rt.process_queue()
        document = await self.document(UUID(order["id"]))
        if document is not None and document.status == "pending":
            rt.queued_documents.append(document.id)
            await rt.process_queue()
        document = await self.document(UUID(order["id"]))
        if document is None:
            raise ApiError(f"{plan.ref}: no quedó documento vigente.")
        if customer.credit_days == 0:
            await self.collect(plan.branch, customer, document.id, plan.day, f"{plan.ref}-RC")

    async def collect(
        self, branch: str, customer: Any, document_id: UUID, day: date, key: str
    ) -> None:
        rt = self.runtime
        receivable = await rt.call("GET", f"/sales/receivables/documents/{document_id}")
        balance = D(str(receivable["balance"]))
        if balance <= 0:
            return
        method = random.Random(key).choice(("cash", "cash", "cash", "card", "transfer"))
        payment: dict[str, Any] = {"method": method, "amount": str(balance)}
        if method != "cash":
            payment["reference"] = f"{'AUT' if method == 'card' else 'TRF'}-{key[-12:]}"
        await rt.call(
            "POST",
            "/sales/receipts",
            json={
                "branch_id": str(self.branches[branch]),
                "customer_id": str(customer.id),
                "received_on": day.isoformat(),
                "payments": [payment],
                "applications": [{"document_id": str(document_id), "amount": str(balance)}],
                "notes": f"Ref. {key}",
                "idempotency_key": f"irvta-{key}",
            },
        )
        rt.report.add("receipts")

    async def collect_credit(self, plans: list[OrderPlan], day: date) -> None:
        for plan in plans:
            customer = self.customers[plan.customer]
            if customer.credit_days == 0 or plan.customer == LATE_PAYER:
                continue
            if plan.day + timedelta(days=customer.credit_days) != day:
                continue
            order = await self.existing(plan.ref)
            if order is None:
                continue
            document = await self.document(order.id)
            if document is not None:
                await self.collect(plan.branch, customer, document.id, day, f"{plan.ref}-RC")

    async def goals(self, first: date, last: date) -> None:
        rt = self.runtime
        goals = []
        for branch_id in self.branches.values():
            analysis = await rt.call(
                "GET",
                "/sales/analytics",
                params={
                    "from": first.isoformat(),
                    "to": last.isoformat(),
                    "branch_id": str(branch_id),
                },
            )
            sold = D(str(analysis["totals"]["net_sales"]))
            if sold > 0:
                goal = (sold * D("1.10")).quantize(D("100"))
                goals.append({"branch_id": str(branch_id), "amount": str(goal)})
        if goals:
            await rt.call("PUT", f"/sales/goals/{first:%Y-%m}", json={"goals": goals})
            rt.report.add("goals", len(goals))


#: El servicio de DTE admite 120 peticiones por minuto; la siembra espera y reintenta la venta.
RATE_LIMITED = "Límite de peticiones"
RATE_LIMIT_RETRIES = 6


def retry_delay(message: str) -> int:
    """Segundos que pide esperar el servicio («Reintenta en 9s.»), con un margen."""
    match = re.search(r"Reintenta en (\d+)s", message)
    return (int(match.group(1)) if match else 20) + 2


async def run_with_retry(sales: Sales, plan: OrderPlan) -> Exception | None:
    """Corre la venta; si el servicio de DTE pide esperar, espera en hora real y la retoma."""
    from seed.seed_grupo_lorena_sales import real_time

    for _attempt in range(RATE_LIMIT_RETRIES):
        try:
            await sales.run(plan)
        except Exception as error:
            if RATE_LIMITED not in str(error):
                return error
            await real_time(lambda delay=retry_delay(str(error)): asyncio.sleep(delay))
        else:
            return None
    return RuntimeError("el servicio de DTE siguió limitando las peticiones.")


async def seed() -> bool:
    from seed.seed_grupo_lorena_sales import capture_queues, on_day
    from seed.seed_impor_repuestos import impor_runtime

    today = datetime.now(TZ).date()
    days = demo_days(today)
    errors: list[str] = []
    async with impor_runtime() as runtime:
        sales = Sales(runtime)
        await sales.load()
        plans = build_plan(days, await sales.stock(), random.Random(SEED))
        with capture_queues(runtime):
            for day in days:
                with on_day(day, time(10)):
                    for plan in [item for item in plans if item.day == day]:
                        error = await run_with_retry(sales, plan)
                        if error is not None:  # el día sigue; se informa al final
                            errors.append(f"{plan.ref}: {error}"[:300])
                with on_day(day, time(17, 30)):
                    await sales.collect_credit(plans, day)
            last = days[-1]
            with on_day(last, time(18)):
                current = today.replace(day=1)
                previous = (current - timedelta(days=1)).replace(day=1)
                await sales.goals(previous, current - timedelta(days=1))
                month_end = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
                await sales.goals(current, month_end - timedelta(days=1))
        print(f"[seed] Ventas de Impor Repuestos: {dict(runtime.report.created)}")
    for message in errors[:20]:
        print(f"[seed] venta con error: {message}")
    return len(errors) <= len(plans) // 10
