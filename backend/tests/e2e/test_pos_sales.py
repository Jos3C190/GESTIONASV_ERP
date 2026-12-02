"""V6c: venta de mostrador de punta a punta.

Una venta de caja crea el pedido (canal pos), la salida de la vitrina por pieza, la factura o el crédito
fiscal y sus pagos; al quedar válido el documento se registra el recibo, la cartera queda en cero y el
arqueo del turno incluye el efectivo ya sin el vuelto.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from app.application.rbac.catalogue import POS_CASHIER_PERMISSIONS, POS_SUPERVISOR_PERMISSIONS
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.inventory import InventoryHandlingUnitModel
from httpx import AsyncClient
from sqlalchemy import select, text

from tests.e2e.test_customers import _geography
from tests.e2e.test_pos_shifts import FIFTY, POS
from tests.e2e.test_sales_discounts import PASSWORD, _login
from tests.e2e.test_sales_invalidations import _process_document
from tests.e2e.test_sales_invoices import _issuer
from tests.e2e.test_sales_orders import _stock
from tests.e2e.test_sales_quotations import _setup

pytestmark = pytest.mark.e2e

D = Decimal
SHOWCASES = f"{POS}/showcases"


def _key() -> str:
    return f"venta-{uuid.uuid4()}"


async def _till(client: AsyncClient) -> dict:
    """Caja con vitrina surtida (10 piezas a $10.00 sin IVA, costo $7.00) y un cajero con turno."""
    admin, body, unit = await _setup(client)
    item_id = await _stock(admin, body, "10")
    branch_id = str(body["branch_id"])
    company_id = uuid.UUID(admin["X-Company-ID"])
    point = await _issuer(company_id, uuid.UUID(branch_id))
    async with async_session_factory() as session:
        handling = await session.scalar(
            select(InventoryHandlingUnitModel).where(
                InventoryHandlingUnitModel.company_id == company_id,
                InventoryHandlingUnitModel.inventory_item_id == item_id,
            )
        )
    assert handling is not None
    showcase = await client.post(
        SHOWCASES,
        json={"branch_id": branch_id, "warehouse_id": str(handling.warehouse_id)},
        headers=admin,
    )
    assert showcase.status_code == 201, showcase.text
    opened = await client.post(
        f"{SHOWCASES}/{branch_id}/open",
        json={"handling_unit_ids": [str(handling.id)], "idempotency_key": _key()},
        headers=admin,
    )
    assert opened.status_code == 201, opened.text
    register = await client.post(
        f"{POS}/registers",
        json={
            "point_of_sale_id": str(point),
            "code": "CAJA-V",
            "name": "Caja de mostrador",
            "opening_float": "50.00",
            "cash_out_approval_threshold": "20.00",
        },
        headers=admin,
    )
    assert register.status_code == 201, register.text
    cashier_id, cashier = await _login(client, superuser=False, permissions=POS_CASHIER_PERMISSIONS)
    shift = await client.post(
        f"{POS}/shifts",
        json={
            "register_id": register.json()["id"],
            "denominations": FIFTY,
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert shift.status_code == 201, shift.text
    return {
        "admin": admin,
        "cashier": cashier,
        "cashier_id": cashier_id,
        "branch_id": branch_id,
        "item_id": str(item_id),
        "line": {
            "product_id": unit["product_id"],
            "variant_id": unit.get("variant_id"),
            "unit_id": unit["unit_id"],
        },
        "shift": shift.json(),
    }


async def _settle(client: AsyncClient, headers: dict[str, str], sale: dict) -> dict:
    await _process_document(sale["document_id"])
    found = await client.get(f"{POS}/sales/{sale['id']}", headers=headers)
    assert found.status_code == 200, found.text
    return found.json()


async def test_cash_sale_issues_invoice_settles_and_counts(e2e_client: AsyncClient) -> None:  # noqa: PLR0915
    till = await _till(e2e_client)
    cashier, line = till["cashier"], till["line"]

    catalog = (await e2e_client.get(f"{POS}/catalog", headers=cashier)).json()
    [item] = [entry for entry in catalog["items"] if entry["inventory_item_id"] == till["item_id"]]
    assert D(item["sellable"]) == D("10")
    assert D(item["units"][0]["list_price"]) == D("10.00")
    assert item["image_url"] is None  # sin foto, la caja dibuja la inicial
    assert item["category"]  # la categoría (o subcategoría) agrupa la cuadrícula

    cart = [{**line, "quantity": "3"}]
    preview = (
        await e2e_client.post(f"{POS}/sales/preview", json={"lines": cart}, headers=cashier)
    ).json()
    assert preview["document_type"] == "01"
    total = D(preview["total"])
    assert total == D("33.90")  # 3 × $10.00 + IVA

    short = await e2e_client.post(
        f"{POS}/sales",
        json={
            "lines": cart,
            "payments": [{"method": "cash", "amount": "30.00"}],
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert short.status_code == 422
    assert short.json()["code"] == "pos_payment_insufficient"
    async with async_session_factory() as session:
        orders = await session.scalar(text("SELECT count(*) FROM sales WHERE channel = 'pos'"))
    assert orders == 0  # una venta rechazada no deja nada

    key = _key()
    body = {
        "lines": cart,
        "payments": [{"method": "cash", "amount": "40.00"}],
        "idempotency_key": key,
    }
    sold = await e2e_client.post(f"{POS}/sales", json=body, headers=cashier)
    assert sold.status_code == 201, sold.text
    sale = sold.json()
    assert sale["code"].startswith("VC-")
    assert sale["document_type"] == "01"
    assert D(sale["total"]) == total
    assert D(sale["change_given"]) == D("6.10")
    assert sale["settled"] is False  # el documento todavía está pendiente
    replay = await e2e_client.post(f"{POS}/sales", json=body, headers=cashier)
    assert replay.status_code == 200
    assert replay.json()["id"] == sale["id"]

    # Salió de la vitrina por pieza; el pedido quedó entregado.
    left = (await e2e_client.get(f"{SHOWCASES}/{till['branch_id']}/stock", headers=cashier)).json()
    assert D(next(i for i in left if i["inventory_item_id"] == till["item_id"])["quantity"]) == D(
        "7"
    )
    order = (await e2e_client.get(f"/api/v1/sales/{sale['sale_id']}", headers=till["admin"])).json()
    assert order["status"] == "confirmed"
    assert order["delivery_progress"] == "complete"

    # Al quedar válido el documento se cobra: la cartera queda en cero.
    settled = await _settle(e2e_client, cashier, sale)
    assert settled["document_status"] == "simulated"
    assert settled["settled"] is True
    assert settled["control_number"]
    document = (
        await e2e_client.get(
            f"/api/v1/sales/receivables/documents/{sale['document_id']}", headers=till["admin"]
        )
    ).json()
    assert D(document["balance"]) == D("0")

    # El arqueo del turno incluye la venta en efectivo, ya sin el vuelto.
    detail = (
        await e2e_client.get(f"{POS}/shifts/{till['shift']['id']}", headers=till["admin"])
    ).json()
    assert D(detail["totals"]["cash_sales"]) == total
    assert D(detail["totals"]["expected_cash"]) == D("50.00") + total
    sales = (
        await e2e_client.get(f"{POS}/shifts/{till['shift']['id']}/sales", headers=cashier)
    ).json()
    assert [item["id"] for item in sales] == [sale["id"]]


async def test_mixed_payment_tax_credit_and_guards(e2e_client: AsyncClient) -> None:  # noqa: PLR0915
    till = await _till(e2e_client)
    cashier, line = till["cashier"], till["line"]

    # Crédito fiscal: alta rápida del contribuyente en caja.
    geography = await _geography()
    taxpayer = await e2e_client.post(
        f"{POS}/customers",
        json={
            "name": "Cafetería La Espiga, S.A. de C.V.",
            "person_type": "2",
            "taxpayer_category": "other",
            "nit": f"0614{uuid.uuid4().int % 10**10:010d}",
            "nrc": "123456-7",
            "activity_code": "56101",
            **geography,
            "address_line": "Avenida Roosevelt 12",
        },
        headers=cashier,
    )
    assert taxpayer.status_code == 201, taxpayer.text
    customer_id = taxpayer.json()["id"]
    found = (
        await e2e_client.get(f"{POS}/customers", params={"search": "Espiga"}, headers=cashier)
    ).json()
    assert customer_id in {item["id"] for item in found}
    # El cajero busca la actividad económica sin permisos de catálogos.
    activities = await e2e_client.get(
        f"{POS}/activities", params={"search": "56101"}, headers=cashier
    )
    assert activities.status_code == 200, activities.text
    assert "56101" in {item["code"] for item in activities.json()}

    cart = [{**line, "quantity": "2"}]
    preview = (
        await e2e_client.post(
            f"{POS}/sales/preview",
            json={"lines": cart, "customer_id": customer_id},
            headers=cashier,
        )
    ).json()
    assert preview["document_type"] == "03"
    total = D(preview["total"])
    sold = await e2e_client.post(
        f"{POS}/sales",
        json={
            "lines": cart,
            "customer_id": customer_id,
            "payments": [
                {
                    "method": "card",
                    "amount": "10.00",
                    "reference": "AUT-778899",
                    "card_last4": "4242",
                },
                {"method": "cash", "amount": str(total)},
            ],
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert sold.status_code == 201, sold.text
    sale = sold.json()
    assert sale["document_type"] == "03"
    assert D(sale["change_given"]) == D("10.00")
    methods = {payment["method"]: D(payment["amount"]) for payment in sale["payments"]}
    assert methods == {"cash": total - D("10.00"), "card": D("10.00")}
    settled = await _settle(e2e_client, cashier, sale)
    assert settled["settled"] is True

    # Sin existencia suficiente en la vitrina, la venta no pasa y no deja rastro.
    too_many = await e2e_client.post(
        f"{POS}/sales",
        json={
            "lines": [{**line, "quantity": "50"}],
            "payments": [{"method": "cash", "amount": "1000.00"}],
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert too_many.status_code == 422
    assert too_many.json()["code"] == "pos_showcase_stock_insufficient"
    async with async_session_factory() as session:
        orders = await session.scalar(text("SELECT count(*) FROM sales WHERE channel = 'pos'"))
    assert orders == 1

    # Un descuento fuera del tope del cajero pide supervisor con PIN.
    big_discount = [{**line, "quantity": "1", "discount_percent": "25"}]
    needs = await e2e_client.post(
        f"{POS}/sales",
        json={
            "lines": big_discount,
            "payments": [{"method": "cash", "amount": "20.00"}],
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert needs.status_code == 422
    assert needs.json()["code"] in {"pos_sale_requires_supervisor", "sales_price_below_cost"}

    # Sin turno abierto no se vende.
    _, stranger = await _login(e2e_client, superuser=False, permissions=POS_CASHIER_PERMISSIONS)
    blocked = await e2e_client.post(
        f"{POS}/sales",
        json={
            "lines": cart,
            "payments": [{"method": "cash", "amount": "100.00"}],
            "idempotency_key": _key(),
        },
        headers=stranger,
    )
    assert blocked.status_code == 422
    assert blocked.json()["code"] == "pos_shift_required"
    # Otro cajero no ve la venta.
    assert (await e2e_client.get(f"{POS}/sales/{sale['id']}", headers=stranger)).status_code == 403
    _, supervisor = await _login(
        e2e_client, superuser=False, permissions=POS_SUPERVISOR_PERMISSIONS
    )
    assert (
        await e2e_client.get(f"{POS}/sales/{sale['id']}", headers=supervisor)
    ).status_code == 200


async def test_supervisor_authorizes_a_discount_at_the_till(e2e_client: AsyncClient) -> None:
    from app.infrastructure.models.rbac import UserRole

    till = await _till(e2e_client)
    cashier, line = till["cashier"], till["line"]
    supervisor_id, supervisor = await _login(
        e2e_client, superuser=False, permissions=POS_SUPERVISOR_PERMISSIONS
    )
    async with async_session_factory() as session:
        role_id = await session.scalar(
            select(UserRole.role_id).where(UserRole.user_id == uuid.UUID(supervisor_id))
        )
    policy = await e2e_client.put(
        f"/api/v1/sales/discount-policies/{role_id}",
        json={"max_line_discount_percent": "10", "max_global_discount_percent": "0"},
        headers=till["admin"],
    )
    assert policy.status_code == 200, policy.text
    assert (
        await e2e_client.put(
            f"{POS}/me/pin", json={"password": PASSWORD, "pin": "482915"}, headers=supervisor
        )
    ).status_code == 204

    # El cajero no tiene tope: un 5 % pide supervisor; con su PIN la venta pasa con su nombre.
    cart = [{**line, "quantity": "1", "discount_percent": "5"}]
    preview = (
        await e2e_client.post(f"{POS}/sales/preview", json={"lines": cart}, headers=cashier)
    ).json()
    assert preview["requires_authorization"] is True
    body = {
        "lines": cart,
        "payments": [{"method": "cash", "amount": preview["total"]}],
    }
    needs = await e2e_client.post(
        f"{POS}/sales", json={**body, "idempotency_key": _key()}, headers=cashier
    )
    assert needs.json()["code"] == "pos_sale_requires_supervisor"
    sold = await e2e_client.post(
        f"{POS}/sales",
        json={
            **body,
            "approval": {"supervisor_id": supervisor_id, "pin": "482915"},
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert sold.status_code == 201, sold.text
    assert sold.json()["authorized_by_name"]

    # Más allá del tope del supervisor, ni con su PIN.
    beyond = await e2e_client.post(
        f"{POS}/sales",
        json={
            "lines": [{**line, "quantity": "1", "discount_percent": "15"}],
            "payments": [{"method": "cash", "amount": "20.00"}],
            "approval": {"supervisor_id": supervisor_id, "pin": "482915"},
            "idempotency_key": _key(),
        },
        headers=cashier,
    )
    assert beyond.json()["code"] in {"pos_sale_beyond_supervisor", "sales_price_below_cost"}
