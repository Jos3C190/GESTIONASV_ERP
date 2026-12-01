"""V6e: devolución en caja con supervisor, ajuste fiscal y reintegro en el arqueo."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from app.application.rbac.catalogue import POS_SUPERVISOR_PERMISSIONS
from app.core.config import settings
from app.infrastructure.db.session import async_session_factory
from httpx import AsyncClient
from sqlalchemy import text

from tests.e2e.test_customers import _geography
from tests.e2e.test_pos_sales import SHOWCASES, _key, _settle, _till
from tests.e2e.test_pos_shifts import POS
from tests.e2e.test_sales_discounts import PASSWORD, _login
from tests.e2e.test_sales_fiscal_returns import _issue
from tests.e2e.test_sales_invalidations import _process_document
from tests.e2e.test_sales_notes import _enable_notes

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not settings.DTE_SERVICE_URL, reason="Sin servicio DTE configurado"),
]

D = Decimal
PIN = "482915"


async def _supervisor(client: AsyncClient) -> dict:
    supervisor_id, headers = await _login(
        client, superuser=False, permissions=POS_SUPERVISOR_PERMISSIONS
    )
    assert (
        await client.put(f"{POS}/me/pin", json={"password": PASSWORD, "pin": PIN}, headers=headers)
    ).status_code == 204
    return {"supervisor_id": supervisor_id, "pin": PIN}


async def _sold(client: AsyncClient, till: dict, body: dict) -> dict:
    sold = await client.post(
        f"{POS}/sales", json={**body, "idempotency_key": _key()}, headers=till["cashier"]
    )
    assert sold.status_code == 201, sold.text
    return await _settle(client, till["cashier"], sold.json())


async def _adjustment(pos_return_id: str) -> tuple[str | None, str | None]:
    async with async_session_factory() as session:
        row = (
            await session.execute(
                text("SELECT fiscal_note_id, fiscal_return_id FROM pos_returns WHERE id = :id"),
                {"id": pos_return_id},
            )
        ).one()
    return (
        str(row.fiscal_note_id) if row.fiscal_note_id else None,
        str(row.fiscal_return_id) if row.fiscal_return_id else None,
    )


async def test_cash_return_of_an_invoice(e2e_client: AsyncClient) -> None:  # noqa: PLR0915
    till = await _till(e2e_client)
    cashier, shift_id = till["cashier"], till["shift"]["id"]
    approval = await _supervisor(e2e_client)
    sale = await _sold(
        e2e_client,
        till,
        {
            "lines": [{**till["line"], "quantity": "3"}],
            "payments": [{"method": "cash", "amount": "50.00"}],
        },
    )
    total = D(sale["total"])

    found = await e2e_client.get(
        f"{POS}/sales/lookup", params={"code": sale["code"]}, headers=cashier
    )
    assert found.status_code == 200, found.text
    assert found.json()["id"] == sale["id"]
    [line] = (await e2e_client.get(f"{POS}/sales/{sale['id']}/returnable", headers=cashier)).json()
    assert D(line["returnable_base"]) == D("3")

    url = f"{POS}/sales/{sale['id']}/returns"
    base = {"reason": "Producto en mal estado", "approval": approval}
    too_many = await e2e_client.post(
        url,
        json={
            **base,
            "lines": [{"delivery_line_id": line["delivery_line_id"], "quantity_base": "4"}],
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert too_many.status_code == 422, too_many.text
    assert too_many.json()["code"] == "pos_return_exceeds_sold"
    no_reference = await e2e_client.post(
        url,
        json={
            **base,
            "lines": [{"delivery_line_id": line["delivery_line_id"], "quantity_base": "1"}],
            "method": "card",
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert no_reference.json()["code"] == "pos_return_reference_required"
    async with async_session_factory() as session:
        assert await session.scalar(text("SELECT count(*) FROM pos_returns")) == 0

    body = {
        **base,
        "lines": [{"delivery_line_id": line["delivery_line_id"], "quantity_base": "1"}],
        "idempotency_key": _key(),
    }
    created = await e2e_client.post(url, json=body, headers=cashier)
    assert created.status_code == 201, created.text
    returned = created.json()
    assert returned["code"].startswith("DC-")
    assert returned["adjustment_kind"] == "return_event"
    assert returned["method"] == "cash"
    amount = D(returned["amount"])
    assert amount == (total / 3).quantize(D("0.01"))
    assert returned["refund_code"] is None  # el retorno aún no está emitido
    replay = await e2e_client.post(url, json=body, headers=cashier)
    assert replay.status_code == 200
    assert replay.json()["id"] == returned["id"]

    # El reintegro resta del efectivo esperado; lo devuelto no vuelve a la vitrina vendible.
    detail = (await e2e_client.get(f"{POS}/shifts/{shift_id}", headers=till["admin"])).json()
    assert D(detail["totals"]["cash_refunds"]) == amount
    assert D(detail["totals"]["expected_cash"]) == D("50.00") + total - amount
    stock = (await e2e_client.get(f"{SHOWCASES}/{till['branch_id']}/stock", headers=cashier)).json()
    assert D(next(i for i in stock if i["inventory_item_id"] == till["item_id"])["quantity"]) == D(
        "7"
    )
    [left] = (await e2e_client.get(f"{POS}/sales/{sale['id']}/returnable", headers=cashier)).json()
    assert D(left["returnable_base"]) == D("2")

    # Emitido el retorno, consultar la devolución registra el reintegro formal contra el recibo.
    _note, event_id = await _adjustment(returned["id"])
    assert event_id is not None
    await _issue(event_id)
    settled = (await e2e_client.get(f"{POS}/returns/{returned['id']}", headers=cashier)).json()
    assert settled["refund_code"].startswith("RI-")
    listed = (await e2e_client.get(f"{POS}/shifts/{shift_id}/returns", headers=cashier)).json()
    assert [item["id"] for item in listed] == [returned["id"]]
    async with async_session_factory() as session:
        assert (
            await session.scalar(
                text("SELECT count(*) FROM audit_logs WHERE action = 'POS_RETURN'")
            )
            == 1
        )

    # Otra persona sin permiso de supervisar no autoriza.
    other_id, _ = await _login(e2e_client, superuser=False, permissions=["pos:sell"])
    refused = await e2e_client.post(
        url,
        json={
            **body,
            "approval": {"supervisor_id": other_id, "pin": PIN},
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert refused.status_code == 403
    assert refused.json()["code"] == "pos_supervisor_invalid"


async def test_tax_credit_return_by_transfer_issues_a_credit_note(e2e_client: AsyncClient) -> None:
    till = await _till(e2e_client)
    cashier = till["cashier"]
    approval = await _supervisor(e2e_client)
    await _enable_notes(e2e_client, till["admin"])
    taxpayer = await e2e_client.post(
        f"{POS}/customers",
        json={
            "name": "Cafetería La Espiga, S.A. de C.V.",
            "person_type": "2",
            "taxpayer_category": "other",
            "nit": f"0614{uuid.uuid4().int % 10**10:010d}",
            "nrc": "123456-7",
            "activity_code": "56101",
            **await _geography(),
            "address_line": "Avenida Roosevelt 12",
        },
        headers=cashier,
    )
    assert taxpayer.status_code == 201, taxpayer.text
    sale = await _sold(
        e2e_client,
        till,
        {
            "lines": [{**till["line"], "quantity": "2"}],
            "customer_id": taxpayer.json()["id"],
            "payments": [{"method": "cash", "amount": "50.00"}],
        },
    )
    [line] = (await e2e_client.get(f"{POS}/sales/{sale['id']}/returnable", headers=cashier)).json()
    created = await e2e_client.post(
        f"{POS}/sales/{sale['id']}/returns",
        json={
            "lines": [{"delivery_line_id": line["delivery_line_id"], "quantity_base": "2"}],
            "method": "transfer",
            "reference": "TRF-445566",
            "reason": "El cliente se equivocó de producto",
            "approval": approval,
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert created.status_code == 201, created.text
    returned = created.json()
    assert returned["adjustment_kind"] == "credit_note"
    assert D(returned["amount"]) == D(sale["total"])
    detail = (
        await e2e_client.get(f"{POS}/shifts/{till['shift']['id']}", headers=till["admin"])
    ).json()
    assert D(detail["totals"]["transfer_refunds"]) == D(sale["total"])

    note_id, _event = await _adjustment(returned["id"])
    assert note_id is not None
    await _process_document(note_id)
    settled = (await e2e_client.get(f"{POS}/returns/{returned['id']}", headers=cashier)).json()
    assert settled["refund_code"].startswith("RI-")
    assert settled["adjustment_control_number"].startswith("DTE-05-")
