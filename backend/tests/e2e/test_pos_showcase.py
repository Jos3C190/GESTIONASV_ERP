"""V6b: crear la vitrina, pasar unidades a vitrina, existencias y conteo de cierre con merma."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from app.application.rbac.catalogue import POS_CASHIER_PERMISSIONS, POS_SUPERVISOR_PERMISSIONS
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.catalog import ProductModel
from httpx import AsyncClient
from sqlalchemy import update

from tests.e2e.test_sales_discounts import _login
from tests.e2e.test_sales_orders import _stock
from tests.e2e.test_sales_quotations import _setup

pytestmark = pytest.mark.e2e

SHOWCASES = "/api/v1/pos/showcases"
D = Decimal


def _key() -> str:
    return f"vitrina-{uuid.uuid4()}"


async def test_showcase_open_units_and_waste_count(e2e_client: AsyncClient) -> None:  # noqa: PLR0915
    admin, body, _ = await _setup(e2e_client)
    item_id = str(await _stock(admin, body, "10"))
    branch_id = str(body["branch_id"])
    _, supervisor = await _login(
        e2e_client, superuser=False, permissions=POS_SUPERVISOR_PERMISSIONS
    )
    _, cashier = await _login(e2e_client, superuser=False, permissions=POS_CASHIER_PERMISSIONS)

    # Sin vitrina, la existencia de vitrina avisa.
    missing = await e2e_client.get(f"{SHOWCASES}/{branch_id}/stock", headers=supervisor)
    assert missing.status_code == 404
    assert missing.json()["code"] == "pos_showcase_not_found"

    # Crear la vitrina pide configurar cajas; una por sucursal.
    [warehouse] = (
        await e2e_client.get(
            f"{SHOWCASES}/warehouse-options", params={"branch_id": branch_id}, headers=admin
        )
    ).json()[:1]
    denied = await e2e_client.post(
        SHOWCASES,
        json={"branch_id": branch_id, "warehouse_id": warehouse["id"]},
        headers=supervisor,
    )
    assert denied.status_code == 403
    created = await e2e_client.post(
        SHOWCASES, json={"branch_id": branch_id, "warehouse_id": warehouse["id"]}, headers=admin
    )
    assert created.status_code == 201, created.text
    assert created.json()["location_code"].startswith("VITRINA")
    again = await e2e_client.post(
        SHOWCASES, json={"branch_id": branch_id, "warehouse_id": warehouse["id"]}, headers=admin
    )
    assert again.status_code == 409

    # Pasar a vitrina: unidades completas y disponibles de la bodega.
    candidates = (
        await e2e_client.get(f"{SHOWCASES}/{branch_id}/candidates", headers=supervisor)
    ).json()
    unit = next(item for item in candidates if item["inventory_item_id"] == item_id)
    assert D(unit["quantity"]) == D("10")
    assert (
        await e2e_client.get(f"{SHOWCASES}/{branch_id}/candidates", headers=cashier)
    ).status_code == 403
    key = _key()
    opened = await e2e_client.post(
        f"{SHOWCASES}/{branch_id}/open",
        json={"handling_unit_ids": [unit["handling_unit_id"]], "idempotency_key": key},
        headers=supervisor,
    )
    assert opened.status_code == 201, opened.text
    [stock] = [item for item in opened.json()["stock"] if item["inventory_item_id"] == item_id]
    assert D(stock["quantity"]) == D("10")
    assert D(stock["sellable"]) == D("10")
    replay = await e2e_client.post(
        f"{SHOWCASES}/{branch_id}/open",
        json={"handling_unit_ids": [unit["handling_unit_id"]], "idempotency_key": key},
        headers=supervisor,
    )
    assert replay.status_code == 200
    again_open = await e2e_client.post(
        f"{SHOWCASES}/{branch_id}/open",
        json={"handling_unit_ids": [unit["handling_unit_id"]], "idempotency_key": _key()},
        headers=supervisor,
    )
    assert again_open.status_code == 409
    assert again_open.json()["code"] == "pos_showcase_unit_unavailable"
    after = (await e2e_client.get(f"{SHOWCASES}/{branch_id}/candidates", headers=supervisor)).json()
    assert unit["handling_unit_id"] not in {item["handling_unit_id"] for item in after}

    # El cajero ve la existencia de vitrina, pero no cuenta.
    seen = await e2e_client.get(f"{SHOWCASES}/{branch_id}/stock", headers=cashier)
    assert seen.status_code == 200
    count_url = f"{SHOWCASES}/{branch_id}/counts"
    assert (
        await e2e_client.post(
            count_url,
            json={
                "lines": [{"inventory_item_id": item_id, "counted_quantity": "10"}],
                "idempotency_key": _key(),
            },
            headers=cashier,
        )
    ).status_code == 403

    # Conteo: contar de más no crea existencia y la merma pide motivo.
    over = await e2e_client.post(
        count_url,
        json={
            "lines": [{"inventory_item_id": item_id, "counted_quantity": "12"}],
            "idempotency_key": _key(),
        },
        headers=supervisor,
    )
    assert over.status_code == 422
    assert over.json()["code"] == "pos_showcase_count_over"
    no_reason = await e2e_client.post(
        count_url,
        json={
            "lines": [{"inventory_item_id": item_id, "counted_quantity": "8"}],
            "idempotency_key": _key(),
        },
        headers=supervisor,
    )
    assert no_reason.json()["code"] == "pos_showcase_waste_reason_required"
    key = _key()
    counted = await e2e_client.post(
        count_url,
        json={
            "lines": [
                {"inventory_item_id": item_id, "counted_quantity": "8", "reason": "Pan aplastado"}
            ],
            "notes": "Cierre del día",
            "idempotency_key": key,
        },
        headers=supervisor,
    )
    assert counted.status_code == 201, counted.text
    result = counted.json()
    assert result["code"].startswith("CV-")
    [line] = result["lines"]
    assert (D(line["system_quantity"]), D(line["counted_quantity"]), D(line["waste_quantity"])) == (
        D("10"),
        D("8"),
        D("2"),
    )
    assert D(result["waste_cost"]) == D("14.00")  # 2 piezas a $7.00
    assert result["movement_id"] is not None
    replayed = await e2e_client.post(
        count_url,
        json={
            "lines": [
                {"inventory_item_id": item_id, "counted_quantity": "8", "reason": "Pan aplastado"}
            ],
            "idempotency_key": key,
        },
        headers=supervisor,
    )
    assert replayed.status_code == 200
    assert replayed.json()["id"] == result["id"]
    [left] = [
        item
        for item in (
            await e2e_client.get(f"{SHOWCASES}/{branch_id}/stock", headers=supervisor)
        ).json()
        if item["inventory_item_id"] == item_id
    ]
    assert D(left["quantity"]) == D("8")
    history = (await e2e_client.get(count_url, headers=supervisor)).json()
    assert [item["id"] for item in history] == [result["id"]]

    # Un conteo exacto no mueve inventario.
    exact = await e2e_client.post(
        count_url,
        json={
            "lines": [{"inventory_item_id": item_id, "counted_quantity": "8"}],
            "idempotency_key": _key(),
        },
        headers=supervisor,
    )
    assert exact.status_code == 201
    assert exact.json()["movement_id"] is None
    assert D(exact.json()["waste_cost"]) == D("0.00")


async def test_showcase_rejects_products_not_for_sale(e2e_client: AsyncClient) -> None:
    """Un insumo (no vendible) no aparece para pasar a vitrina ni se puede abrir en ella."""
    admin, body, unit_key = await _setup(e2e_client)
    item_id = str(await _stock(admin, body, "5"))
    branch_id = str(body["branch_id"])
    [warehouse] = (
        await e2e_client.get(
            f"{SHOWCASES}/warehouse-options", params={"branch_id": branch_id}, headers=admin
        )
    ).json()[:1]
    created = await e2e_client.post(
        SHOWCASES, json={"branch_id": branch_id, "warehouse_id": warehouse["id"]}, headers=admin
    )
    assert created.status_code == 201, created.text
    candidates = (await e2e_client.get(f"{SHOWCASES}/{branch_id}/candidates", headers=admin)).json()
    unit = next(item for item in candidates if item["inventory_item_id"] == item_id)

    async with async_session_factory() as session:
        await session.execute(
            update(ProductModel)
            .where(ProductModel.id_product == int(unit_key["product_id"]))
            .values(can_sell=False)
        )
        await session.commit()

    after = (await e2e_client.get(f"{SHOWCASES}/{branch_id}/candidates", headers=admin)).json()
    assert item_id not in {item["inventory_item_id"] for item in after}
    refused = await e2e_client.post(
        f"{SHOWCASES}/{branch_id}/open",
        json={"handling_unit_ids": [unit["handling_unit_id"]], "idempotency_key": _key()},
        headers=admin,
    )
    assert refused.status_code == 409
    assert refused.json()["code"] == "pos_showcase_unit_unavailable"


async def test_showcase_returns_units_to_the_warehouse(e2e_client: AsyncClient) -> None:
    """Un producto que dejó de venderse vuelve de la vitrina a la bodega, sin pérdida."""
    from app.infrastructure.models.inventory import InventoryHandlingUnitModel
    from app.infrastructure.models.product_image import ProductImageModel
    from sqlalchemy import select

    admin, body, unit_key = await _setup(e2e_client)
    item_id = str(await _stock(admin, body, "5"))
    branch_id = str(body["branch_id"])
    [warehouse] = (
        await e2e_client.get(
            f"{SHOWCASES}/warehouse-options", params={"branch_id": branch_id}, headers=admin
        )
    ).json()[:1]
    assert (
        await e2e_client.post(
            SHOWCASES,
            json={"branch_id": branch_id, "warehouse_id": warehouse["id"]},
            headers=admin,
        )
    ).status_code == 201
    candidates = (await e2e_client.get(f"{SHOWCASES}/{branch_id}/candidates", headers=admin)).json()
    unit = next(item for item in candidates if item["inventory_item_id"] == item_id)
    opened = await e2e_client.post(
        f"{SHOWCASES}/{branch_id}/open",
        json={"handling_unit_ids": [unit["handling_unit_id"]], "idempotency_key": _key()},
        headers=admin,
    )
    assert opened.status_code == 201, opened.text

    # La caja muestra la foto de portada y la categoría del producto.
    async with async_session_factory() as session:
        session.add(
            ProductImageModel(
                product_id=int(unit_key["product_id"]),
                source_type="external",
                url="https://images.example.com/pan.jpg",
                alt_text="Pan",
                position=0,
                is_cover=True,
            )
        )
        await session.execute(
            update(ProductModel)
            .where(ProductModel.id_product == int(unit_key["product_id"]))
            .values(can_sell=False)
        )
        await session.commit()
    stock = (await e2e_client.get(f"{SHOWCASES}/{branch_id}/stock", headers=admin)).json()
    [row] = [item for item in stock if item["inventory_item_id"] == item_id]
    assert row["for_sale"] is False  # ya no se vende: toca devolverlo

    key = _key()
    refused = await e2e_client.post(
        f"{SHOWCASES}/{branch_id}/return",
        json={
            "handling_unit_ids": [str(uuid.uuid4())],
            "reason": "Ya no se vende",
            "idempotency_key": key,
        },
        headers=admin,
    )
    assert refused.status_code == 409
    assert refused.json()["code"] == "pos_showcase_unit_not_in_showcase"
    body_in = {
        "handling_unit_ids": [unit["handling_unit_id"]],
        "reason": "Insumo: ya no se vende",
        "idempotency_key": _key(),
    }
    returned = await e2e_client.post(f"{SHOWCASES}/{branch_id}/return", json=body_in, headers=admin)
    assert returned.status_code == 201, returned.text
    assert item_id not in {item["inventory_item_id"] for item in returned.json()["stock"]}
    replay = await e2e_client.post(f"{SHOWCASES}/{branch_id}/return", json=body_in, headers=admin)
    assert replay.status_code == 200
    async with async_session_factory() as session:
        moved = await session.scalar(
            select(InventoryHandlingUnitModel).where(
                InventoryHandlingUnitModel.id == uuid.UUID(unit["handling_unit_id"])
            )
        )
    assert moved is not None
    assert moved.opened_at is None
    assert str(moved.location_id) == returned.json()["location_id"]
    assert Decimal(moved.quantity_base) == Decimal(unit["quantity"])
