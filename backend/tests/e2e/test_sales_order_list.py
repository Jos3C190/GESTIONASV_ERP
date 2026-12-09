"""UX de Ventas: la lista de pedidos busca y dice si cada pedido está facturado y cobrado."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from app.core.config import settings
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.sales_fiscal import SalesFiscalDocumentModel
from httpx import AsyncClient
from sqlalchemy import update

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


async def test_fiscal_documents_newest_issue_first(e2e_client: AsyncClient) -> None:
    """Se ordena por fecha de emisión, no por cuándo se creó la fila."""
    admin, _order, _point, issued = await _issued(e2e_client)
    async with async_session_factory() as session:
        # Emitido "en el futuro" aunque su fila no sea la última creada: debe ir primero.
        await session.execute(
            update(SalesFiscalDocumentModel)
            .where(SalesFiscalDocumentModel.id == uuid.UUID(issued["id"]))
            .values(issued_at=datetime(2099, 1, 1, tzinfo=UTC))
        )
        await session.commit()
    listed = await e2e_client.get(
        "/api/v1/sales/fiscal-documents", params={"size": 5}, headers=admin
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["items"][0]["id"] == issued["id"]


async def test_fiscal_documents_filter_by_customer(e2e_client: AsyncClient) -> None:
    """El detalle del cliente lista solo sus documentos fiscales."""
    admin, order, _point, issued = await _issued(e2e_client)
    mine = await e2e_client.get(
        "/api/v1/sales/fiscal-documents",
        params={"customer_id": order["customer_id"], "size": 100},
        headers=admin,
    )
    assert mine.status_code == 200, mine.text
    assert issued["id"] in {row["id"] for row in mine.json()["items"]}
    assert all(row["customer_name"] == order["customer_name"] for row in mine.json()["items"])

    other = await e2e_client.get(
        "/api/v1/sales/fiscal-documents",
        params={"customer_id": str(uuid.uuid4())},
        headers=admin,
    )
    assert other.status_code == 200, other.text
    assert other.json()["total"] == 0
