"""Compras de Impor Repuestos de punta a punta (paso ``purchases`` de la demostración).

Cada bodega (la central de Santa Rosa de Lima y la de cada tienda) pide sus repuestos con una
solicitud de compra; Compras cotiza a cada proveedor según lo que surte, registra la respuesta,
evalúa y elige la oferta, emite la orden de compra, la aprueba y la envía. La bodega recibe con la
factura (CCF) del proveedor, verifica, mide, etiqueta y ubica cada caja en un estante, así que el
kardex, la valuación, los saldos y el libro de compras salen del código real.

Las compras ocurren a inicio del mes anterior (reloj movido, como la semilla de ventas V9b), para que
las ventas del mes tengan existencias. Además quedan documentos a medio camino para mostrar cada
estado: una solicitud enviada sin aprobar, una cotización esperando respuesta y una orden enviada
sin recibir.

Cada documento lleva ``Ref. IRDEMO-…`` en sus notas: una nueva corrida lo encuentra y continúa.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from seed.impor_repuestos_data import (
    BRANCHES,
    CENTRAL_WAREHOUSE,
    COMPANY_ID,
    HQ,
    PARTS,
    PARTS_BY_SKU,
    REF,
    SUPPLIERS,
    PartSeed,
    SupplierSeed,
    store_warehouse,
)

VAT = Decimal("13")


def marker(key: str) -> str:
    return f"Ref. {REF}-{key}"


def purchase_day(today: date) -> date:
    """Segundo día hábil del mes anterior: ahí llegan las compras de la demostración."""
    first = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    day = first + timedelta(days=1)
    while day.weekday() == 6:
        day += timedelta(days=1)
    return day


def quantity_for(part: PartSeed, central: bool) -> Decimal:
    """La central recibe cuatro cajas de cada repuesto; cada tienda, tres."""
    return Decimal(part.pack * (4 if central else 3))


def lines_by_supplier() -> dict[str, list[PartSeed]]:
    grouped: dict[str, list[PartSeed]] = {item.code: [] for item in SUPPLIERS}
    for part in PARTS:
        supplier = next(item for item in SUPPLIERS if part.category in item.categories)
        grouped[supplier.code].append(part)
    return grouped


class Purchasing:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self.products: dict[str, int] = {}
        self.suppliers: dict[str, int] = {}
        self.warehouses: dict[str, Any] = {}
        self.branches: dict[str, UUID] = {}

    async def load(self) -> None:
        rt = self.runtime
        self.products = {
            row.sku: row.id_product
            for row in await rt.rows(
                "SELECT sku, id_product FROM products WHERE company_id = :c AND deleted_at IS NULL",
                c=COMPANY_ID,
            )
        }
        self.suppliers = {
            row.code: row.id_supplier
            for row in await rt.rows(
                "SELECT code, id_supplier FROM suppliers WHERE company_id = :c", c=COMPANY_ID
            )
        }
        self.warehouses = {
            row.code: row
            for row in await rt.rows(
                "SELECT id, code, branch_id FROM warehouses WHERE company_id = :c", c=COMPANY_ID
            )
        }
        self.branches = {
            row.code: row.id
            for row in await rt.rows(
                "SELECT id, code FROM branches WHERE company_id = :c", c=COMPANY_ID
            )
        }

    async def _find(self, table: str, key: str) -> Any | None:
        rows = await self.runtime.rows(
            f"SELECT id, status FROM {table} WHERE company_id = :c AND notes LIKE :m",
            c=COMPANY_ID,
            m=f"%{marker(key)}%",
        )
        return rows[0] if rows else None

    # ------------------------------------------------------------------ solicitud
    async def request(
        self,
        key: str,
        warehouse_code: str,
        parts: list[tuple[PartSeed, Decimal]],
        justification: str,
        state: str = "approved",
    ) -> str:
        rt = self.runtime
        warehouse = self.warehouses[warehouse_code]
        found = await self._find("purchase_requests", f"SOL-{key}")
        if found is None:
            created = await rt.call(
                "POST",
                "/purchase-requests",
                json={
                    "branch_id": str(warehouse.branch_id),
                    "warehouse_id": str(warehouse.id),
                    "required_date": (datetime.now(UTC) + timedelta(days=7)).isoformat(),
                    "justification": justification,
                    "notes": f"Reposición de {warehouse_code}. {marker('SOL-' + key)}",
                    "details": [
                        {"product_id": self.products[part.sku], "quantity": str(quantity)}
                        for part, quantity in parts
                    ],
                },
            )
            rt.report.add("purchase_requests")
            request_id, status = created["id"], created["status"]
        else:
            request_id, status = str(found.id), found.status
        if status == "draft" and state != "draft":
            await rt.call("POST", f"/purchase-requests/{request_id}/submit")
            status = "submitted"
        if status == "submitted" and state == "approved":
            await rt.call("POST", f"/purchase-requests/{request_id}/approve")
        return str(request_id)

    # ---------------------------------------------------------------- cotización
    async def quotation(
        self,
        key: str,
        supplier: SupplierSeed,
        request_id: str,
        skus: set[str],
        respond: bool = True,
    ) -> dict[str, Any]:
        rt = self.runtime
        found = await self._find("purchase_quotations", f"COT-{key}")
        if found is None:
            request = await rt.call("GET", f"/purchase-requests/{request_id}")
            by_product = {pid: sku for sku, pid in self.products.items()}
            lines = [
                {"purchase_request_detail_id": detail["id"], "quantity": detail["quantity"]}
                for detail in request["details"]
                if by_product.get(int(detail["product_id"])) in skus
            ]
            quotation = await rt.call(
                "POST",
                "/purchase-quotations",
                json={
                    "supplier_id": self.suppliers[supplier.code],
                    "currency": "USD",
                    "requests": [{"purchase_request_id": request_id, "lines": lines}],
                    "notes": f"Solicitud de precios a {supplier.name}. {marker('COT-' + key)}",
                },
            )
            rt.report.add("purchase_quotations")
        else:
            quotation = await rt.call("GET", f"/purchase-quotations/{found.id}")
        qid = quotation["id"]
        if quotation["status"] == "draft":
            quotation = await rt.call("POST", f"/purchase-quotations/{qid}/send")
        if quotation["status"] == "requested" and respond:
            now = datetime.now(UTC)
            sku_by_product = {pid: sku for sku, pid in self.products.items()}
            quotation = await rt.call(
                "PUT",
                f"/purchase-quotations/{qid}/response",
                json={
                    "quotation_date": now.isoformat(),
                    "valid_until": (now + timedelta(days=30)).isoformat(),
                    "payment_terms": supplier.payment_terms,
                    "delivery_days": supplier.delivery_days,
                    "notes": "Precios en dólares, IVA aparte. Garantía de fábrica.",
                    "lines": [
                        {
                            "product_id": row["product_id"],
                            "unit_id": row["unit_id"],
                            "offered_quantity": row["quantity"],
                            "available_quantity": row["quantity"],
                            "unit_price": str(
                                PARTS_BY_SKU[sku_by_product[int(row["product_id"])]].cost
                            ),
                            "tax_rate": str(VAT),
                        }
                        for row in quotation["details"]
                    ],
                },
            )
        if quotation["status"] == "received":
            quotation = await rt.call("POST", f"/purchase-quotations/{qid}/evaluate")
        if quotation["status"] == "under_evaluation":
            quotation = await rt.call("POST", f"/purchase-quotations/{qid}/select")
        return dict(quotation)

    # ---------------------------------------------------------------------- orden
    async def order(
        self, key: str, quotation: dict[str, Any], warehouse_code: str, target: str
    ) -> dict[str, Any]:
        rt = self.runtime
        warehouse = self.warehouses[warehouse_code]
        found = await self._find("purchase_orders", f"OC-{key}")
        if found is None:
            created = await rt.call(
                "POST",
                "/purchase-orders",
                json={
                    "purchase_quotation_id": quotation["id"],
                    "branch_id": str(warehouse.branch_id),
                    "warehouse_id": str(warehouse.id),
                    "expected_date": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
                    "lines": [
                        {"purchase_quotation_detail_id": row["id"], "quantity": row["quantity"]}
                        for row in quotation["details"]
                    ],
                    "notes": f"Entrega en {warehouse_code}. {marker('OC-' + key)}",
                },
            )
            rt.report.add("purchase_orders")
            order_id, status = created["id"], created["status"]
        else:
            order_id, status = str(found.id), found.status
        for current, action in (
            ("draft", "submit"),
            ("pending_approval", "approve"),
            ("approved", "send"),
        ):
            if status == current and target != current:
                status = (await rt.call("POST", f"/purchase-orders/{order_id}/{action}"))["status"]
        return dict(await rt.call("GET", f"/purchase-orders/{order_id}"))

    # ------------------------------------------------------------------ recepción
    async def receive(self, key: str, po: dict[str, Any], invoice: str, day: date) -> None:
        rt = self.runtime
        found = await self._find("purchases", f"REC-{key}")
        if found is None:
            created = await rt.call(
                "POST",
                "/purchases",
                json={
                    "purchase_order_id": po["id"],
                    "supplier_invoice_number": invoice,
                    "supplier_invoice_date": day.isoformat(),
                    "lines": [
                        {
                            "purchase_order_detail_id": row["id"],
                            "quantity_received": row["quantity"],
                        }
                        for row in po["details"]
                    ],
                    "notes": f"Recepción de {po['code']} con CCF {invoice}. {marker('REC-' + key)}",
                },
            )
            rt.report.add("purchases")
            purchase_id, status = created["id"], created["status"]
        else:
            purchase_id, status = str(found.id), found.status
        if status == "draft":
            status = (await rt.call("POST", f"/purchases/{purchase_id}/receive"))["status"]
        if status == "received":
            await self._retaceo(purchase_id, key)
            purchase = await rt.call("GET", f"/purchases/{purchase_id}")
            dock = await self._location(po["warehouse_id"], "REC-01")
            await rt.call(
                "POST",
                f"/purchases/{purchase_id}/verify",
                json={
                    "lines": [
                        {
                            "purchase_detail_id": row["id"],
                            "quantity_accepted": row["quantity_received"],
                            "inventory_location_id": str(dock),
                        }
                        for row in purchase["details"]
                    ]
                },
            )
        await self.place(UUID(str(purchase_id)), UUID(str(po["warehouse_id"])))

    async def _retaceo(self, purchase_id: str, key: str) -> None:
        rt = self.runtime
        rows = await rt.rows(
            "SELECT id, status FROM retaceos WHERE company_id = :c AND purchase_id = :p "
            "AND status <> 'cancelled'",
            c=COMPANY_ID,
            p=UUID(purchase_id),
        )
        if rows:
            retaceo_id, status = str(rows[0].id), rows[0].status
        else:
            created = await rt.call(
                "POST",
                "/retaceos",
                json={
                    "purchase_id": purchase_id,
                    "import_data": None,
                    "total_freight": "0",
                    "total_dai": "0",
                    "total_expenses": "0",
                    "notes": f"Compra local: sin DAI ni flete. {marker('RET-' + key)}",
                },
            )
            retaceo_id, status = created["id"], created["status"]
        for current, action in (
            ("draft", "calculate"),
            ("calculated", "verify"),
            ("verified", "close"),
        ):
            if status == current:
                status = (await rt.call("POST", f"/retaceos/{retaceo_id}/{action}"))["status"]

    async def _location(self, warehouse_id: Any, code: str) -> UUID:
        [row] = await self.runtime.rows(
            "SELECT id FROM locations WHERE warehouse_id = :w AND code = :code",
            w=UUID(str(warehouse_id)),
            code=code,
        )
        return UUID(str(row.id))

    async def place(self, purchase_id: UUID, warehouse_id: UUID) -> None:
        """Mide, etiqueta y ubica en un estante cada caja recibida."""
        rt = self.runtime
        units = await rt.rows(
            "SELECT hu.id, hu.code, hu.quantity_base, hu.measurement_status, p.sku "
            "FROM inventory_handling_units hu "
            "JOIN inventory_lots lot ON lot.id = hu.inventory_lot_id "
            "JOIN inventory_items i ON i.id = hu.inventory_item_id "
            "JOIN products p ON p.id_product = i.product_id "
            "WHERE lot.purchase_id = :p AND hu.inventory_posted_at IS NULL "
            "AND hu.closed_at IS NULL ORDER BY hu.code",
            p=purchase_id,
        )
        shelves = [
            row.code
            for row in await rt.rows(
                "SELECT code FROM locations WHERE warehouse_id = :w AND storage_eligible "
                "AND location_type = 'standard' ORDER BY code",
                w=warehouse_id,
            )
        ]
        for index, unit in enumerate(units):
            part = PARTS_BY_SKU[unit.sku]
            boxes = Decimal(unit.quantity_base) / Decimal(part.pack)
            weight = (
                part.weight_kg * Decimal(unit.quantity_base) + boxes * Decimal("0.4")
            ).quantize(Decimal("0.001"))
            volume = (part.volume_m3 * Decimal(unit.quantity_base) * Decimal("1.15")).quantize(
                Decimal("0.0001")
            )
            if unit.measurement_status != "verified":
                await rt.call(
                    "PATCH",
                    f"/inventory/handling-units/{unit.id}/measurements",
                    json={
                        "measures": {"gross_weight_kg": str(weight), "volume_m3": str(volume)},
                        "source": "manual",
                    },
                )
            [fresh] = await rt.rows(
                "SELECT label_revision FROM inventory_handling_units WHERE id = :id", id=unit.id
            )
            printed = await rt.call(
                "POST",
                "/inventory/labels/prints",
                json={
                    "idempotency_key": f"irdemo-print-{unit.id}-{fresh.label_revision}",
                    "handling_unit_id": str(unit.id),
                    "quantity_printed": 1,
                    "print_date": datetime.now(UTC).date().isoformat(),
                    "reason": "initial",
                },
            )
            await rt.call(
                "POST",
                "/inventory/labels/confirmations",
                json={
                    "idempotency_key": f"irdemo-label-{unit.id}-{fresh.label_revision}",
                    "handling_unit_id": str(unit.id),
                    "handling_unit_code": unit.code,
                    "label_print_id": printed["id"],
                },
            )
            await rt.call(
                "POST",
                f"/inventory/preparation/{unit.id}/place",
                json={
                    "idempotency_key": f"irdemo-place-{unit.id}",
                    "quantity_base": str(unit.quantity_base),
                    "unit_scan": unit.code,
                    "location_scan": shelves[index % len(shelves)],
                },
            )
            rt.report.add("boxes_placed")


async def _replenish(purchasing: Purchasing, warehouse_code: str, central: bool, day: date) -> None:
    short = warehouse_code.removeprefix("IR-")
    for number, (supplier_code, parts) in enumerate(lines_by_supplier().items(), start=1):
        supplier = next(item for item in SUPPLIERS if item.code == supplier_code)
        key = f"{short}-{number}"
        request_id = await purchasing.request(
            key,
            warehouse_code,
            [(part, quantity_for(part, central)) for part in parts],
            f"Reposición mensual de {', '.join(supplier.categories).lower()}.",
        )
        quotation = await purchasing.quotation(
            key, supplier, request_id, {part.sku for part in parts}
        )
        po = await purchasing.order(key, quotation, warehouse_code, "sent")
        invoice = f"CCF-{supplier_code[-3:]}-{day:%m%d}{number:02d}{len(short):02d}"
        await purchasing.receive(key, po, invoice, day)


async def _pending_documents(purchasing: Purchasing) -> None:
    """Documentos a medio camino para mostrar cada estado del módulo de compras."""
    tires = [PARTS_BY_SKU[sku] for sku in ("LLA-AUT-001", "LLA-AUT-002", "LLA-PIC-001")]
    lubes = [PARTS_BY_SKU[sku] for sku in ("LUB-MOT-001", "LUB-MOT-002", "LUB-REF-001")]
    supplier = next(item for item in SUPPLIERS if item.code == "PROV-IR-003")
    # Orden enviada al proveedor, pendiente de recibir en la central.
    request_id = await purchasing.request(
        "CENTRAL-LLANTAS",
        CENTRAL_WAREHOUSE,
        [(part, Decimal(8)) for part in tires],
        "Temporada de fin de año: más llantas de pickup y automóvil.",
    )
    quotation = await purchasing.quotation(
        "CENTRAL-LLANTAS", supplier, request_id, {part.sku for part in tires}
    )
    await purchasing.order("CENTRAL-LLANTAS", quotation, CENTRAL_WAREHOUSE, "sent")
    # Cotización enviada, esperando la respuesta del proveedor.
    request_id = await purchasing.request(
        "SM-LUBRICANTES",
        store_warehouse("IR-SM-01"),
        [(part, Decimal(12)) for part in lubes],
        "Promoción de cambio de aceite en San Miguel.",
    )
    await purchasing.quotation(
        "SM-LUBRICANTES", supplier, request_id, {part.sku for part in lubes}, respond=False
    )
    # Solicitud de La Unión enviada, esperando la aprobación de Compras.
    await purchasing.request(
        "LU-BATERIAS",
        store_warehouse("IR-LU-01"),
        [(PARTS_BY_SKU["ELE-BAT-001"], Decimal(4)), (PARTS_BY_SKU["ELE-BAT-002"], Decimal(4))],
        "Clientes de la frontera piden baterías para pickup.",
        state="submitted",
    )


async def seed() -> bool:
    from seed.seed_grupo_lorena_sales import on_day
    from seed.seed_impor_repuestos import impor_runtime

    today = datetime.now(UTC).date()
    day = purchase_day(today)
    async with impor_runtime() as runtime:
        purchasing = Purchasing(runtime)
        await purchasing.load()
        with on_day(day, time(9)):
            await _replenish(purchasing, CENTRAL_WAREHOUSE, True, day)
            for branch in BRANCHES:
                await _replenish(purchasing, store_warehouse(branch.code), False, day)
        await _pending_documents(purchasing)
        print(f"[seed] Compras de Impor Repuestos: {dict(runtime.report.created)}")
    return HQ in purchasing.branches
