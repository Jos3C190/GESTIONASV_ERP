"""Product detail: stock per warehouse, only in the warehouses the user may consult."""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.inventory import InventoryItemModel
from app.infrastructure.models.organization import Location
from sqlalchemy import select

from tests.e2e.test_inventory_preparation import _operator_headers
from tests.e2e.test_purchase_orders import _headers, _reference_ids

pytestmark = pytest.mark.e2e


async def test_product_stock_by_warehouse_respects_scope(e2e_client):
    client = e2e_client
    company, _, warehouse, product, _, currency = await _reference_ids()
    headers = await _headers(client, company_id=company, username="stock-admin", is_superuser=True)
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

    today = datetime.now(ZoneInfo("America/El_Salvador")).date()
    opened = await client.post(
        "/api/v1/inventory/product-opening",
        headers=headers,
        json={
            "warehouse_id": str(warehouse),
            "inventory_item_id": str(item_id),
            "location_id": str(location_id),
            "quantity_base": "40",
            "unit_cost": "2.50",
            "gross_weight_kg": "1",
            "volume_m3": "0.001",
            "operational_date": today.isoformat(),
            "expiry_date": (today + timedelta(days=20)).isoformat(),
            "document_reference": "ACTA-STOCK-01",
            "reason": "Conteo físico inicial autorizado",
            "idempotency_key": str(uuid.uuid4()),
            "lot_code": "STOCK-01",
        },
    )
    assert opened.status_code == 200, opened.text

    url = f"/api/v1/inventory/products/{product}/stock"
    listed = await client.get(url, headers=headers)
    assert listed.status_code == 200, listed.text
    row = next(r for r in listed.json() if r["warehouse_id"] == str(warehouse))
    assert Decimal(row["quantity_base"]) >= 40
    assert Decimal(row["available_base"]) <= Decimal(row["quantity_base"])
    assert row["warehouse_name"]
    assert row["base_unit_symbol"]
    assert row["nearest_expiry"] is not None
    assert "cost" not in listed.text

    operator = await _operator_headers(client, company, warehouse)
    scoped = await client.get(url, headers=operator)
    assert scoped.status_code == 200, scoped.text
    assert {r["warehouse_id"] for r in scoped.json()} == {str(warehouse)}

    missing = await client.get("/api/v1/inventory/products/999999999/stock", headers=headers)
    assert missing.status_code == 404
