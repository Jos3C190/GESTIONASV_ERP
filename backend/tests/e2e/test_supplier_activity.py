"""Supplier detail: purchases and open purchase orders of the supplier."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient

from tests.e2e.test_purchase_orders import _headers, _reference_ids, _sent_order

pytestmark = pytest.mark.e2e


async def test_supplier_summary_counts_open_orders_and_received_purchases(
    e2e_client: AsyncClient,
) -> None:
    client = e2e_client
    company_id, branch_id, warehouse_id, product_id, supplier_id, currency = await _reference_ids()
    headers = await _headers(
        client, company_id=company_id, username="supplier-activity", is_superuser=True
    )
    orders_url = f"/api/v1/purchase-orders/suppliers/{supplier_id}/summary"
    purchases_url = f"/api/v1/purchases/suppliers/{supplier_id}/summary"
    before = (await client.get(purchases_url, headers=headers)).json()

    order = await _sent_order(
        client,
        headers=headers,
        branch_id=branch_id,
        warehouse_id=warehouse_id,
        product_id=product_id,
        supplier_id=supplier_id,
        currency=currency,
    )
    orders = await client.get(orders_url, headers=headers)
    assert orders.status_code == 200, orders.text
    open_total = next(row for row in orders.json()["open_totals"] if row["currency"] == currency)
    assert open_total["count"] >= 1
    assert Decimal(open_total["total"]) >= Decimal(str(order["total"]))
    assert orders.json()["order_count"] >= 1
    assert orders.json()["last_order_at"] is not None

    detail = order["details"][0]
    draft = await client.post(
        "/api/v1/purchases",
        headers=headers,
        json={
            "purchase_order_id": order["id"],
            "supplier_invoice_number": "FAC-ACT-001",
            "supplier_invoice_date": datetime.now(UTC).date().isoformat(),
            "lines": [{"purchase_order_detail_id": detail["id"], "quantity_received": "2.000000"}],
        },
    )
    assert draft.status_code == 201, draft.text
    # El borrador no es una compra todavía.
    unchanged = (await client.get(purchases_url, headers=headers)).json()
    assert unchanged["purchase_count"] == before["purchase_count"]

    received = await client.post(f"/api/v1/purchases/{draft.json()['id']}/receive", headers=headers)
    assert received.status_code == 200, received.text
    purchases = await client.get(purchases_url, headers=headers)
    assert purchases.status_code == 200, purchases.text
    data = purchases.json()
    assert data["purchase_count"] == before["purchase_count"] + 1
    assert data["year"] == datetime.now(ZoneInfo("America/El_Salvador")).year
    year_total = next(row for row in data["year_totals"] if row["currency"] == currency)
    assert Decimal(year_total["total"]) >= Decimal(draft.json()["total"])
    assert data["last_purchase_at"] is not None

    scoped = await client.get(purchases_url, params={"branch_id": str(branch_id)}, headers=headers)
    assert scoped.status_code == 200, scoped.text
    assert scoped.json()["purchase_count"] >= 1

    missing = await client.get("/api/v1/purchases/suppliers/999999999/summary", headers=headers)
    assert missing.status_code == 404


async def test_supplier_summary_requires_permissions(e2e_client: AsyncClient) -> None:
    company_id, _branch, _warehouse, _product, supplier_id, _currency = await _reference_ids()
    headers = await _headers(
        e2e_client, company_id=company_id, username="supplier-activity-none", is_superuser=False
    )
    for url in (
        f"/api/v1/purchases/suppliers/{supplier_id}/summary",
        f"/api/v1/purchase-orders/suppliers/{supplier_id}/summary",
    ):
        response = await e2e_client.get(url, headers=headers)
        assert response.status_code == 403, response.text
