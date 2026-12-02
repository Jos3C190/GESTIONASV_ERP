"""V6f: recorrido completo de la caja.

Turno → venta en efectivo y venta con tarjeta → devolución con supervisor → cierre ciego → aprobación del
supervisor → depósito, y las facturas de la caja en el libro de consumidor final del mes.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from app.application.rbac.catalogue import POS_SUPERVISOR_PERMISSIONS
from app.core.config import settings
from httpx import AsyncClient

from tests.e2e.test_pos_returns import PIN, _adjustment, _sold
from tests.e2e.test_pos_sales import _key, _till
from tests.e2e.test_pos_shifts import POS
from tests.e2e.test_sales_discounts import PASSWORD, _login
from tests.e2e.test_sales_fiscal_returns import _issue

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not settings.DTE_SERVICE_URL, reason="Sin servicio DTE configurado"),
]

D = Decimal
TZ = ZoneInfo("America/El_Salvador")
BILLS = (D("20"), D("10"), D("5"), D("1"))
COINS = (D("0.25"), D("0.10"), D("0.05"), D("0.01"))


def count_of(amount: Decimal) -> list[dict[str, object]]:
    """El efectivo de ``amount`` en billetes y monedas, como lo cuenta el cajero."""

    left, lines = amount, []
    for form, values in (("bill", BILLS), ("coin", COINS)):
        for value in values:
            quantity = int(left // value)
            if quantity:
                lines.append({"form": form, "denomination": str(value), "quantity": quantity})
                left -= value * quantity
    assert left == 0
    return lines


async def test_till_day_from_opening_to_deposit(e2e_client: AsyncClient) -> None:  # noqa: PLR0915
    till = await _till(e2e_client)
    cashier, shift = till["cashier"], till["shift"]
    supervisor_id, supervisor = await _login(
        e2e_client, superuser=False, permissions=POS_SUPERVISOR_PERMISSIONS
    )
    assert (
        await e2e_client.put(
            f"{POS}/me/pin", json={"password": PASSWORD, "pin": PIN}, headers=supervisor
        )
    ).status_code == 204

    # Dos ventas: efectivo y tarjeta.
    cash_sale = await _sold(
        e2e_client,
        till,
        {
            "lines": [{**till["line"], "quantity": "3"}],
            "payments": [{"method": "cash", "amount": "50.00"}],
        },
    )
    # La tarjeta no da vuelto: se cobra exacto con el total que calcula el servidor.
    preview = (
        await e2e_client.post(
            f"{POS}/sales/preview",
            json={"lines": [{**till["line"], "quantity": "2"}]},
            headers=cashier,
        )
    ).json()
    card_sale = await _sold(
        e2e_client,
        till,
        {
            "lines": [{**till["line"], "quantity": "2"}],
            "payments": [
                {
                    "method": "card",
                    "amount": preview["total"],
                    "reference": "AUT-123456",
                    "card_last4": "4242",
                }
            ],
        },
    )
    assert cash_sale["settled"]
    assert card_sale["settled"]

    # Devuelve una pieza de la venta en efectivo, con el PIN del supervisor.
    [line] = (
        await e2e_client.get(f"{POS}/sales/{cash_sale['id']}/returnable", headers=cashier)
    ).json()
    returned = await e2e_client.post(
        f"{POS}/sales/{cash_sale['id']}/returns",
        json={
            "lines": [{"delivery_line_id": line["delivery_line_id"], "quantity_base": "1"}],
            "reason": "Producto en mal estado",
            "approval": {"supervisor_id": supervisor_id, "pin": PIN},
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert returned.status_code == 201, returned.text
    refund = D(returned.json()["amount"])
    _note, event_id = await _adjustment(returned.json()["id"])
    assert event_id is not None
    await _issue(event_id)

    # Cierre ciego: cuenta exactamente lo que debe haber y declara el lote de la tarjeta.
    expected_cash = D("50.00") + D(cash_sale["total"]) - refund
    current = (await e2e_client.get(f"{POS}/shifts/{shift['id']}", headers=cashier)).json()
    assert current["shift"]["expected_cash"] is None  # el cajero nunca ve el esperado
    counted = await e2e_client.post(
        f"{POS}/shifts/{shift['id']}/count",
        json={
            "expected_version": current["shift"]["version"],
            "denominations": count_of(expected_cash),
            "declared_card": card_sale["total"],
            "declared_transfer": "0",
        },
        headers=cashier,
    )
    assert counted.status_code == 200, counted.text

    review = (await e2e_client.get(f"{POS}/shifts/{shift['id']}", headers=supervisor)).json()
    totals = review["totals"]
    assert D(totals["expected_cash"]) == expected_cash
    assert D(totals["cash_refunds"]) == refund
    assert D(totals["expected_card"]) == D(card_sale["total"])
    sales = (await e2e_client.get(f"{POS}/shifts/{shift['id']}/sales", headers=supervisor)).json()
    assert {item["id"] for item in sales} == {cash_sale["id"], card_sale["id"]}
    returns = (
        await e2e_client.get(f"{POS}/shifts/{shift['id']}/returns", headers=supervisor)
    ).json()
    assert returns[0]["refund_code"].startswith("RI-")

    approved = await e2e_client.post(
        f"{POS}/shifts/{shift['id']}/approve",
        json={"expected_version": counted.json()["version"], "retained_float": "50.00"},
        headers=supervisor,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "closed"
    assert D(approved.json()["cash_difference"]) == D("0.00")

    # Depósito de lo vendido en efectivo menos el reintegro (el fondo se queda en la caja).
    [candidate] = [
        item
        for item in (
            await e2e_client.get(
                f"{POS}/deposits/candidates",
                params={"branch_id": till["branch_id"]},
                headers=supervisor,
            )
        ).json()
        if item["shift_id"] == shift["id"]
    ]
    assert D(candidate["amount"]) == expected_cash - D("50.00")
    deposit = await e2e_client.post(
        f"{POS}/deposits",
        json={
            "branch_id": till["branch_id"],
            "shift_ids": [shift["id"]],
            "deposited_on": datetime.now(TZ).date().isoformat(),
            "bank_name": "Banco Agrícola",
            "account_reference": "Cuenta corriente 0001",
            "slip_number": f"BOL-{_key()[-8:]}",
            "deposited_amount": candidate["amount"],
            "idempotency_key": _key(),
        },
        headers=supervisor,
    )
    assert deposit.status_code == 201, deposit.text

    # Las dos facturas de la caja están en el libro de consumidor final del mes.
    period = f"{datetime.now(TZ).date():%Y-%m}"
    month = (await e2e_client.get(f"/api/v1/fiscal-books/{period}", headers=till["admin"])).json()
    controls = {
        value
        for line in month["consumer_book"]
        for value in (line["first_control"], line["last_control"])
    }
    for sale in (cash_sale, card_sale):
        number = int(sale["control_number"].rsplit("-", 1)[-1])
        assert sale["control_number"] in controls or any(
            int(line["first_control"].rsplit("-", 1)[-1])
            <= number
            <= int(line["last_control"].rsplit("-", 1)[-1])
            for line in month["consumer_book"]
            if line["first_control"] and line["last_control"]
        )
