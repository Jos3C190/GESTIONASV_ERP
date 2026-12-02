"""UX de Ventas: la lista de pedidos busca y dice si cada pedido está facturado y cobrado."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.core.config import settings
from httpx import AsyncClient

from tests.e2e.test_sales_invalidations import _issued

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not settings.DTE_SERVICE_URL, reason="Sin servicio DTE configurado"),
]


async def test_order_list_searches_and_shows_billing(e2e_client: AsyncClient) -> None:
    admin, order, _point, issued = await _issued(e2e_client)

    found = await e2e_client.get(
        "/api/v1/sales", params={"search": order["code"][-6:].lower()}, headers=admin
    )
    assert found.status_code == 200, found.text
    [item] = [row for row in found.json()["items"] if row["id"] == order["id"]]
    billing = item["billing"]
    assert billing["document_status"] == "simulated"
    assert billing["control_number"] == issued["control_number"]
    # Sin cobros, el saldo es el total del documento.
    assert Decimal(billing["balance"]) == Decimal(issued["total"])

    by_customer = await e2e_client.get(
        "/api/v1/sales", params={"search": order["customer_name"][:5]}, headers=admin
    )
    assert order["id"] in {row["id"] for row in by_customer.json()["items"]}
    nothing = await e2e_client.get(
        "/api/v1/sales", params={"search": "no-existe-xyz"}, headers=admin
    )
    assert nothing.json()["meta"]["total"] == 0

    detail = await e2e_client.get(f"/api/v1/sales/{order['id']}", headers=admin)
    assert detail.status_code == 200, detail.text
    assert detail.json()["billing"]["control_number"] == issued["control_number"]
