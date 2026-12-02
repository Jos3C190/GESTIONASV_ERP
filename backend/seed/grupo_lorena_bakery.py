"""Producción de panadería por ajuste de entrada (bloque V6f).

La panadería no tiene módulo de producción: lo horneado entra al inventario con un ajuste de entrada,
como lo haría el encargado de bodega. Cada bandeja o caja es una unidad logística nueva en cuarentena;
el ajuste lleva su hoja de producción como comprobante, se aprueba y se aplica, y cada unidad se mide,
se etiqueta y se libera a disponible.

Lo usan la semilla del mes de ventas (V9b) y la de la caja de demostración (V6f). Una corrida repetida
con la misma clave no crea otro ajuste.
"""

from __future__ import annotations

import hashlib
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from seed.grupo_lorena_bakery_data import COUNTER_BY_SKU, box_measures
from seed.grupo_lorena_media import COMPANY_ID

#: Una solicitud de ajuste admite hasta 100 líneas.
MAX_LINES = 100


class ProductionUnavailableError(RuntimeError):
    """El almacenamiento de documentos o el antivirus no responden: se reintenta después."""


async def _locations(runtime: Any, warehouse_id: UUID) -> list[UUID]:
    rows = await runtime.rows(
        "SELECT l.id FROM locations l LEFT JOIN inventory_handling_units hu "
        "ON hu.location_id = l.id AND hu.closed_at IS NULL AND hu.quantity_base > 0 "
        "WHERE l.warehouse_id = :w AND l.storage_eligible AND l.is_active "
        "AND l.lifecycle_status = 'active' AND l.deleted_at IS NULL "
        "AND l.location_type NOT IN ('virtual', 'showcase', 'vehicle') "
        "GROUP BY l.id, l.code ORDER BY count(hu.id), l.code",
        w=warehouse_id,
    )
    if not rows:
        raise RuntimeError("La bodega no tiene ubicaciones de almacenamiento activas.")
    return [row.id for row in rows]


async def _items(runtime: Any) -> dict[str, UUID]:
    rows = await runtime.rows(
        "SELECT p.sku, i.id FROM products p JOIN inventory_items i ON i.company_id = p.company_id "
        "AND i.product_id = p.id_product AND i.variant_id IS NULL "
        "WHERE p.company_id = :c AND p.sku = ANY(:skus)",
        c=COMPANY_ID,
        skus=list(COUNTER_BY_SKU),
    )
    return {row.sku: row.id for row in rows}


#: Motivo y comprobante del ajuste: lo horneado del día o la existencia inicial de bebidas.
PRODUCTION = (
    "Producción de panadería del día (pan y pasteles horneados).",
    "Hoja de producción de panadería",
)
OPENING_DRINKS = (
    "Existencia inicial de bebidas para la caja de demostración.",
    "Acta de existencia inicial de bebidas",
)


async def _attach_sheet(
    runtime: Any, adjustment: dict[str, Any], day: date, key: str, title: str
) -> None:
    """Hoja de producción o acta (PNG de demostración) como comprobante del ajuste."""

    from app.core.config import settings
    from app.infrastructure.object_storage import S3ObjectStorage

    from seed.grupo_lorena_documents import (
        CONTENT_TYPE,
        DocumentSeed,
        _put,
        document_pipeline_ready,
        render_demo_document,
    )

    if not await document_pipeline_ready():
        raise ProductionUnavailableError(
            "El almacenamiento de documentos o el antivirus no responden; se reintenta después."
        )
    totals: dict[str, int] = {}
    for line in adjustment["lines"]:
        name = str(line.get("product_name") or line.get("inventory_item_id"))
        totals[name] = totals.get(name, 0) + 1
    payload = render_demo_document(
        DocumentSeed(
            category_code="production_sheet",
            title=title,
            reference_code=key,
            issuer="Grupo Lorena · Panadería",
            issued_on=day,
            lines=tuple(
                f"{count} caja(s) o bandeja(s): {name}" for name, count in sorted(totals.items())
            )[:8],
        )
    )
    checksum = hashlib.sha256(payload).hexdigest()
    ticket = await runtime.call(
        "POST",
        f"/inventory/adjustments/{adjustment['id']}/documents",
        json={
            "file_name": f"produccion-{key}.png",
            "content_type": CONTENT_TYPE,
            "size_bytes": len(payload),
            "checksum_sha256": checksum,
        },
    )
    document_id = UUID(ticket["document_id"])
    [asset] = await runtime.rows(
        "SELECT object_key FROM document_assets WHERE id = :id", id=document_id
    )
    await _put(S3ObjectStorage(settings), asset.object_key, document_id, checksum, payload)
    await runtime.call(
        "POST", f"/inventory/adjustments/{adjustment['id']}/documents/{document_id}/complete"
    )


async def release_unit(runtime: Any, _sku: str, unit_id: UUID) -> None:
    """Libera a disponible una unidad horneada (ya medida en el ajuste).

    Lo que entra por ajuste no tiene lote de recepción y no lleva etiqueta de recepción.
    """

    [unit] = await runtime.rows(
        "SELECT id, location_id, quantity_base, inventory_item_id, stock_status "
        "FROM inventory_handling_units WHERE id = :id",
        id=unit_id,
    )
    if unit.stock_status == "available":
        return
    key = f"bakery-release-{unit.id}"
    await runtime.call(
        "POST",
        "/inventory/movements/confirm",
        json={
            "idempotency_key": key,
            "source_reference": f"quarantine-release:{unit.id}:{key}",
            "movement_type": "putaway",
            "lines": [
                {
                    "inventory_item_id": str(unit.inventory_item_id),
                    "handling_unit_id": str(unit.id),
                    "from_location_id": str(unit.location_id),
                    "to_location_id": str(unit.location_id),
                    "from_stock_status": "quarantine",
                    "to_stock_status": "available",
                    "quantity_base": str(unit.quantity_base),
                }
            ],
        },
    )


async def produce(
    runtime: Any,
    *,
    warehouse_id: UUID,
    boxes: dict[str, int],
    key: str,
    day: date,
    finish: Any = release_unit,
    real_time: Any = None,
    purpose: tuple[str, str] = PRODUCTION,
) -> list[tuple[str, UUID]]:
    """Hornea ``boxes`` bandejas por producto en la bodega. Devuelve (sku, unidad) liberadas.

    ``finish(runtime, sku, unit_id)`` libera cada unidad (``release_unit``) y
    ``real_time(call)`` corre ``call`` con la hora real si el reloj está movido. ``purpose`` es el
    motivo del ajuste y el título del comprobante (``OPENING_DRINKS`` para las bebidas).
    """

    async def now(call: Any) -> Any:
        return await call()

    items = await _items(runtime)
    lines: list[tuple[str, dict[str, Any]]] = []
    locations = await _locations(runtime, warehouse_id)
    for sku, count in boxes.items():
        product = COUNTER_BY_SKU[sku]
        weight, volume = box_measures(sku, Decimal(product.pack))
        for _ in range(count):
            lines.append(
                (
                    sku,
                    {
                        "inventory_item_id": str(items[sku]),
                        "location_id": str(locations[len(lines) % len(locations)]),
                        "direction": "increase",
                        "quantity_base": str(product.pack),
                        "stock_status": "quarantine",
                        "documented_unit_cost": str(product.unit_cost),
                        "actual_gross_weight_kg": str(weight),
                        "actual_volume_m3": str(volume),
                    },
                )
            )
    released: list[tuple[str, UUID]] = []
    for number, start in enumerate(range(0, len(lines), MAX_LINES), start=1):
        chunk = lines[start : start + MAX_LINES]
        part = f"{key}-{number:02d}"
        released += await _apply_chunk(
            runtime, warehouse_id, chunk, part, day, finish, real_time or now, purpose
        )
    return released


async def _apply_chunk(
    runtime: Any,
    warehouse_id: UUID,
    chunk: list[tuple[str, dict[str, Any]]],
    key: str,
    day: date,
    finish: Any,
    real_time: Any,
    purpose: tuple[str, str],
) -> list[tuple[str, UUID]]:
    found = await runtime.rows(
        "SELECT id FROM inventory_adjustments WHERE company_id = :c AND document_reference = :ref "
        "AND status <> 'cancelled'",
        c=COMPANY_ID,
        ref=key,
    )
    if found:
        adjustment = await runtime.call("GET", f"/inventory/adjustments/{found[0].id}")
    else:
        adjustment = await runtime.call(
            "POST",
            "/inventory/adjustments",
            json={
                "idempotency_key": f"bakery-{key}",
                "warehouse_id": str(warehouse_id),
                "operational_date": day.isoformat(),
                "accounting_date": day.isoformat(),
                "reason": purpose[0],
                "document_reference": key,
                "notes": "Producción de demostración: entra por ajuste de entrada.",
                "lines": [line for _, line in chunk],
            },
        )
        runtime.report.add("production_adjustments")
    if adjustment["status"] == "draft":
        documents = await runtime.rows(
            "SELECT 1 FROM inventory_adjustment_documents WHERE adjustment_id = :id "
            "AND upload_completed_at IS NOT NULL",
            id=adjustment["id"],
        )
        if not documents:
            # El almacenamiento rechaza firmas con el reloj de demostración movido.
            await real_time(lambda: _attach_sheet(runtime, adjustment, day, key, purpose[1]))
        adjustment = await runtime.call("GET", f"/inventory/adjustments/{adjustment['id']}")
        adjustment = await runtime.call(
            "POST",
            f"/inventory/adjustments/{adjustment['id']}/approve",
            json={"expected_version": adjustment["version"]},
        )
    if adjustment["status"] == "approved":
        adjustment = await runtime.call(
            "POST",
            f"/inventory/adjustments/{adjustment['id']}/apply",
            json={"idempotency_key": f"bakery-apply-{key}"},
        )
    units = await runtime.rows(
        "SELECT p.sku, ml.handling_unit_id FROM inventory_adjustment_details d "
        "JOIN inventory_movement_lines ml ON ml.id = d.movement_line_id "
        "JOIN inventory_items i ON i.id = d.inventory_item_id "
        "JOIN products p ON p.id_product = i.product_id "
        "WHERE d.adjustment_id = :id ORDER BY d.line_number",
        id=adjustment["id"],
    )
    for unit in units:
        await finish(runtime, unit.sku, unit.handling_unit_id)
    return [(unit.sku, unit.handling_unit_id) for unit in units]
