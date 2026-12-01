"""V6d: tiquete de 80 mm, reimpresión y correo de una venta de caja."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.application.rbac.catalogue import POS_CASHIER_PERMISSIONS, POS_SUPERVISOR_PERMISSIONS
from app.infrastructure.db.session import async_session_factory
from httpx import AsyncClient
from sqlalchemy import text

from tests.e2e.test_pos_sales import _key, _settle, _till
from tests.e2e.test_pos_shifts import POS
from tests.e2e.test_sales_discounts import _login

pytestmark = pytest.mark.e2e

D = Decimal


async def test_ticket_reprint_and_email(e2e_client: AsyncClient) -> None:  # noqa: PLR0915
    till = await _till(e2e_client)
    cashier = till["cashier"]
    sold = await e2e_client.post(
        f"{POS}/sales",
        json={
            "lines": [{**till["line"], "quantity": "2"}],
            "payments": [{"method": "cash", "amount": "30.00"}],
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert sold.status_code == 201, sold.text
    sale = sold.json()

    # Mientras el documento se emite no hay tiquete.
    early = await e2e_client.get(f"{POS}/sales/{sale['id']}/ticket", headers=cashier)
    assert early.status_code == 409, early.text
    assert early.json()["code"] == "pos_ticket_not_ready"

    await _settle(e2e_client, cashier, sale)
    found = await e2e_client.get(f"{POS}/sales/{sale['id']}/ticket", headers=cashier)
    assert found.status_code == 200, found.text
    ticket = found.json()
    assert ticket["sale_code"] == sale["code"]
    assert ticket["document_type"] == "01"
    assert ticket["document_name"] == "Factura"
    assert ticket["status"] == "simulated"
    assert ticket["qr_url"] is None  # un documento simulado no se consulta en Hacienda
    assert ticket["control_number"].startswith("DTE-01-")
    assert ticket["shift_code"] == till["shift"]["code"]
    assert ticket["cashier_name"] == sale["cashier_name"]
    assert ticket["register_code"] == "CAJA-V"
    assert ticket["reprint"] is False
    assert len(ticket["lines"]) == 1
    assert D(ticket["lines"][0]["quantity"]) == D("2")
    assert D(ticket["totals"]["total"]) == D(sale["total"])
    assert ticket["totals"]["total_in_words"]
    assert [p["method"] for p in ticket["payments"]] == ["cash"]
    assert D(ticket["change_given"]) == D(sale["change_given"])

    # El cajero reimprime en su turno abierto; queda en la bitácora.
    again = await e2e_client.post(f"{POS}/sales/{sale['id']}/reprint", headers=cashier)
    assert again.status_code == 200, again.text
    assert again.json()["reprint"] is True
    async with async_session_factory() as session:
        logged = await session.scalar(
            text(
                "SELECT count(*) FROM audit_logs WHERE action = 'REPRINT_POS_TICKET' "
                "AND resource_id = :id"
            ),
            {"id": sale["id"]},
        )
    assert logged == 1

    # Otro cajero no ve ni reimprime el tiquete; el supervisor sí.
    _, stranger = await _login(e2e_client, superuser=False, permissions=POS_CASHIER_PERMISSIONS)
    assert (
        await e2e_client.get(f"{POS}/sales/{sale['id']}/ticket", headers=stranger)
    ).status_code == 403
    denied = await e2e_client.post(f"{POS}/sales/{sale['id']}/reprint", headers=stranger)
    assert denied.status_code == 403
    assert denied.json()["code"] == "pos_reprint_forbidden"
    _, supervisor = await _login(
        e2e_client, superuser=False, permissions=POS_SUPERVISOR_PERMISSIONS
    )
    assert (
        await e2e_client.post(f"{POS}/sales/{sale['id']}/reprint", headers=supervisor)
    ).status_code == 200

    # El correo usa el envío del documento fiscal: sin correo saliente configurado, lo avisa.
    mail = await e2e_client.post(
        f"{POS}/sales/{sale['id']}/email",
        json={"recipients": ["cliente@example.com"]},
        headers=cashier,
    )
    assert mail.status_code in (202, 422), mail.text
    if mail.status_code == 422:
        assert mail.json()["code"] == "sales_invoice_email_unavailable"
    else:
        assert mail.json()["recipients"] == ["cliente@example.com"]
    assert (
        await e2e_client.post(
            f"{POS}/sales/{sale['id']}/email", json={"recipients": None}, headers=stranger
        )
    ).status_code == 403
