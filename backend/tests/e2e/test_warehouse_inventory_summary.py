"""Warehouse inventory summary: real stock, expiry and value only with valuation permission."""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.inventory import InventoryItemModel
from app.infrastructure.models.organization import Location, Warehouse
from sqlalchemy import select

from tests.e2e.test_inventory_preparation import _operator_headers
from tests.e2e.test_purchase_orders import _headers, _reference_ids

pytestmark = pytest.mark.e2e


async def test_summary_counts_stock_expiry_and_hides_value_without_permission(e2e_client):
    client = e2e_client
    company, _, warehouse, product, _, currency = await _reference_ids()
    headers = await _headers(
        client, company_id=company, username="summary-admin", is_superuser=True
    )
    overview = (await client.get("/api/v1/inventory/valuation", headers=headers)).json()
    cut = await client.post(
        "/api/v1/inventory/valuation/opening",
        headers=headers,
        json={
            "currency": currency,
            "reference": "Apertura de empresa vacía",
            "approved": True,
            "snapshot_fingerprint": overview["snapshot_fingerprint"],
            "lines": [],
        },
    )
    assert cut.status_code == 200, cut.text
    async with async_session_factory() as session:
        item = await session.scalar(
            select(InventoryItemModel).where(
                InventoryItemModel.company_id == company, InventoryItemModel.product_id == product
            )
        )
        location = await session.scalar(
            select(Location).where(
                Location.warehouse_id == warehouse,
                Location.storage_eligible.is_(True),
                Location.is_active.is_(True),
                Location.lifecycle_status == "active",
            )
        )
        assert item is not None
        assert location is not None
        item_id, location_id = item.id, location.id
        source = await session.get(Warehouse, warehouse)
        empty = Warehouse(
            company_id=company,
            branch_id=source.branch_id,
            warehouse_category_id=source.warehouse_category_id,
            code="SUMMARY-EMPTY",
            name="Almacén vacío",
            is_central=False,
        )
        session.add(empty)
        await session.flush()
        empty_id = empty.id
        await session.commit()

    today = datetime.now(ZoneInfo("America/El_Salvador")).date()
    opened = await client.post(
        "/api/v1/inventory/product-opening",
        headers=headers,
        json={
            "warehouse_id": str(warehouse),
            "inventory_item_id": str(item_id),
            "location_id": str(location_id),
            "quantity_base": "80",
            "unit_cost": "6.80",
            "gross_weight_kg": "1",
            "volume_m3": "0.001",
            "operational_date": today.isoformat(),
            "expiry_date": (today + timedelta(days=10)).isoformat(),
            "document_reference": "ACTA-RESUMEN-01",
            "reason": "Conteo físico inicial autorizado",
            "idempotency_key": str(uuid.uuid4()),
            "lot_code": "RESUMEN-01",
        },
    )
    assert opened.status_code == 200, opened.text

    url = f"/api/v1/inventory/warehouses/{warehouse}/inventory-summary"
    summary = await client.get(url, headers=headers)
    assert summary.status_code == 200, summary.text
    data = summary.json()
    assert data["sku_count"] >= 1
    assert data["occupied_locations"] >= 1
    assert data["active_locations"] >= data["occupied_locations"]
    assert data["expiring_soon"] >= 1
    assert data["incoming_movements_month"] >= 1
    assert data["active_users_30d"] >= 1
    assert data["valuation_status"] == "visible"
    assert Decimal(data["inventory_value"]) >= Decimal("544")
    assert data["turnover_12m"] is not None
    top = next(row for row in data["top_products"] if row["inventory_item_id"] == str(item_id))
    assert Decimal(top["quantity_base"]) >= 80
    assert top["nearest_expiry"] == (today + timedelta(days=10)).isoformat()
    assert Decimal(top["value"]) >= Decimal("544")
    assert data["top_categories"]
    assert data["top_categories"][0]["sku_count"] >= 1

    operator = await _operator_headers(client, company, warehouse)
    restricted = await client.get(url, headers=operator)
    assert restricted.status_code == 200, restricted.text
    hidden = restricted.json()
    assert hidden["valuation_status"] == "restricted"
    assert hidden["inventory_value"] is None
    assert hidden["turnover_12m"] is None
    assert all(row["value"] is None for row in hidden["top_products"])
    assert hidden["sku_count"] == data["sku_count"]
    assert "cost" not in restricted.text

    other = f"/api/v1/inventory/warehouses/{empty_id}/inventory-summary"
    assert (await client.get(other, headers=operator)).status_code == 403
    vacant = await client.get(other, headers=headers)
    assert vacant.status_code == 200, vacant.text
    assert vacant.json()["sku_count"] == 0
    assert vacant.json()["top_products"] == []
    assert Decimal(vacant.json()["inventory_value"]) == 0
    assert vacant.json()["turnover_12m"] is None
