"""Catálogo de mostrador y caja de Grupo Lorena (bloque V6f, UX de Ventas bloque 3).

Paso siempre activo de la siembra, después de listas de precios y descuentos:

* Agrega los productos elaborados (pan salado, pan dulce y pasteles) como vendibles y no comprables, y
  las bebidas como vendibles y comprables, cada uno en su subcategoría (es el filtro de la caja), con
  su artículo de inventario y sus precios de Mostrador (con IVA) y Mayoreo (sin IVA).
* Deja los insumos de la siembra del catálogo como no vendibles: se compran y se consumen.
* Fija los topes de descuento de CAJERO (3 % por línea) y SUPERVISOR_TIENDA (10 % por línea, 5 % global):
  sin topes un rol no puede dar descuento en caja.

Solo agrega lo que falta y no cambia precios ni topes que alguien haya tocado. Ejecutar dentro del
contenedor del backend: ``uv run --no-sync python -m seed.seed_grupo_lorena_pos_catalog``.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from sqlalchemy import func, select, update

from seed.grupo_lorena_bakery_data import (
    COUNTER_PRODUCTS,
    LEGACY_SUBCATEGORY,
    POS_ROLE_POLICIES,
    SUBCATEGORY_DESCRIPTIONS,
    SUPPLY_SKUS,
)
from seed.seed_grupo_lorena import COMPANY_ID, SUPER_ADMIN_USERNAME


def product_values(
    product: Any, category_id: int, subcategory_id: int, unit_id: int
) -> dict[str, Any]:
    return {
        "sku": product.sku,
        "name": product.name,
        "id_category": category_id,
        "id_sub_category": subcategory_id,
        "internal_code": product.sku.replace("PRD-", "INT-"),
        "purchase_unit": unit_id,
        "sale_unit": unit_id,
        "presentation": product.presentation,
        "description": product.description,
        "variant_mode": "standalone",
        "product_kind": "goods",
        "tax_treatment": "taxed",
        "lifecycle_status": "active",
        "can_sell": True,
        "can_purchase": product.purchasable,
        "keywords": list(product.keywords),
        "weight": product.unit_weight_kg,
        "weight_unit": "kg",
    }


async def _category(session: Any, name: str) -> Any:
    from app.infrastructure.models.catalog import CategoryModel

    category = await session.scalar(
        select(CategoryModel).where(
            CategoryModel.company_id == COMPANY_ID,
            func.lower(CategoryModel.name) == name.casefold(),
            CategoryModel.deleted_at.is_(None),
        )
    )
    if category is None:
        raise RuntimeError(f"Falta la categoría «{name}»: ejecute primero el catálogo.")
    return category


async def _subcategory(session: Any, category_id: int, name: str) -> Any:
    from app.infrastructure.models.catalog import SubCategoryModel

    subcategory = await session.scalar(
        select(SubCategoryModel).where(
            SubCategoryModel.company_id == COMPANY_ID,
            SubCategoryModel.id_category == category_id,
            func.lower(SubCategoryModel.name) == name.casefold(),
            SubCategoryModel.deleted_at.is_(None),
        )
    )
    if subcategory is None:
        subcategory = SubCategoryModel(
            company_id=COMPANY_ID,
            id_category=category_id,
            name=name,
            description=SUBCATEGORY_DESCRIPTIONS.get(name),
        )
        session.add(subcategory)
        await session.flush()
    return subcategory


async def _products(session: Any) -> dict[str, int]:
    """Crea o restaura los productos de mostrador y deja los insumos como no vendibles.

    Un producto que seguía en la antigua subcategoría «Pan y Pasteles» pasa a la suya; la antigua se
    da de baja cuando queda vacía. Una subcategoría elegida a mano no se toca.
    """

    from app.infrastructure.models.catalog import ProductModel, SubCategoryModel, UnitModel

    unit_id = await session.scalar(
        select(UnitModel.id_unit).where(
            UnitModel.owner_company_id.is_(None), func.lower(UnitModel.code) == "unit"
        )
    )
    if unit_id is None:
        raise RuntimeError("Falta la unidad «Unidad (u)».")
    legacy = set(
        await session.scalars(
            select(SubCategoryModel.id_sub_category).where(
                SubCategoryModel.company_id == COMPANY_ID,
                func.lower(SubCategoryModel.name) == LEGACY_SUBCATEGORY.casefold(),
            )
        )
    )
    ids: dict[str, int] = {}
    for product in COUNTER_PRODUCTS:
        category = await _category(session, product.category)
        subcategory = await _subcategory(session, category.id_category, product.subcategory)
        values = product_values(
            product, category.id_category, subcategory.id_sub_category, int(unit_id)
        )
        found = await session.scalar(
            select(ProductModel)
            .where(
                ProductModel.company_id == COMPANY_ID,
                func.lower(ProductModel.sku) == product.sku.casefold(),
            )
            .execution_options(include_deleted=True)
            .limit(1)
        )
        if found is None:
            found = ProductModel(company_id=COMPANY_ID, **values)
            session.add(found)
        else:
            found.deleted_at = None
            found.is_active = True
            found.can_sell = True
            found.lifecycle_status = "active"
            if found.id_sub_category is None or found.id_sub_category in legacy:
                found.id_category = category.id_category
                found.id_sub_category = subcategory.id_sub_category
        await session.flush()
        ids[product.sku] = found.id_product
        await _photo(session, found.id_product, product)
    await session.execute(
        update(ProductModel)
        .where(
            ProductModel.company_id == COMPANY_ID,
            ProductModel.sku.in_(SUPPLY_SKUS),
            ProductModel.can_sell.is_(True),
        )
        .values(can_sell=False)
    )
    await _retire_legacy(session, legacy)
    return ids


async def _retire_legacy(session: Any, legacy: set[int]) -> None:
    """Da de baja la antigua subcategoría «Pan y Pasteles» si ya no tiene productos."""

    from app.infrastructure.models.catalog import ProductModel, SubCategoryModel

    for subcategory_id in legacy:
        used = await session.scalar(
            select(ProductModel.id_product)
            .where(ProductModel.id_sub_category == subcategory_id)
            .execution_options(include_deleted=True)
            .limit(1)
        )
        if used is None:
            await session.execute(
                update(SubCategoryModel)
                .where(
                    SubCategoryModel.id_sub_category == subcategory_id,
                    SubCategoryModel.deleted_at.is_(None),
                )
                .values(deleted_at=func.now())
            )


async def _photo(session: Any, product_id: int, product: Any) -> None:
    """Foto de portada (externa, de Unsplash) si el producto aún no tiene ninguna."""

    from app.infrastructure.models.product_image import ProductImageModel

    if product.image_url is None:
        return
    has = await session.scalar(
        select(ProductImageModel.id).where(ProductImageModel.product_id == product_id).limit(1)
    )
    if has is not None:
        return
    session.add(
        ProductImageModel(
            product_id=product_id,
            source_type="external",
            url=product.image_url,
            alt_text=f"{product.name} (foto: {product.photo[1]} en Unsplash)"[:160],
            position=0,
            is_cover=True,
        )
    )
    await session.flush()


async def _inventory_items(product_ids: dict[str, int]) -> None:
    """Artículo de inventario de cada elaborado, por la API (con su bitácora)."""

    from app.infrastructure.db.session import session_scope
    from app.infrastructure.models.catalog import UnitModel
    from app.infrastructure.models.inventory import InventoryItemModel

    from seed.seed_grupo_lorena_sales import inprocess_runtime

    async with session_scope() as session:
        unit_id = await session.scalar(
            select(UnitModel.id_unit).where(
                UnitModel.owner_company_id.is_(None), func.lower(UnitModel.code) == "unit"
            )
        )
        existing = set(
            await session.scalars(
                select(InventoryItemModel.product_id).where(
                    InventoryItemModel.company_id == COMPANY_ID,
                    InventoryItemModel.product_id.in_(product_ids.values()),
                    InventoryItemModel.variant_id.is_(None),
                )
            )
        )
    missing = [product_id for product_id in product_ids.values() if product_id not in existing]
    if not missing:
        return
    async with inprocess_runtime() as runtime:
        for product_id in missing:
            await runtime.call(
                "POST",
                "/inventory/items",
                json={"product_id": product_id, "base_unit_id": unit_id},
            )


async def _valuation_opening() -> None:
    """Saldo inicial de la valuación aprobado (vacío) en una base nueva, sin existencias.

    Sin él, ningún ajuste ni recepción con costo se puede aplicar. Si ya hay existencias sin saldo
    inicial, se deja para que lo apruebe una persona con los costos reales.
    """
    from seed.seed_grupo_lorena_sales import inprocess_runtime

    async with inprocess_runtime() as runtime:
        overview = await runtime.call("GET", "/inventory/valuation")
        if overview.get("setting") is not None:
            return
        if overview.get("physical_stock"):
            print("[seed] Panadería: hay existencias sin saldo inicial; apruébelo en Valuación.")
            return
        await runtime.call(
            "POST",
            "/inventory/valuation/opening",
            json={
                "currency": "USD",
                "reference": "Apertura de la valuación (base nueva, sin existencias)",
                "snapshot_fingerprint": overview["snapshot_fingerprint"],
                "approved": True,
                "lines": [],
            },
        )


async def _prices(session: Any, actor: uuid.UUID) -> None:
    from app.application.price_lists import PriceListUseCases
    from app.infrastructure.repositories.price_list_repository import (
        SqlAlchemyPriceListRepository,
    )

    from seed.seed_grupo_lorena_price_lists import _set_missing, wholesale_price

    prices = PriceListUseCases(SqlAlchemyPriceListRepository(session))
    lists = {item.code: item for item in await prices.list_lists(COMPANY_ID)}
    if not {"MOSTRADOR", "MAYOREO"} <= set(lists):
        raise RuntimeError("Faltan las listas de precios Mostrador y Mayoreo.")
    counter = {product.sku: product.counter_price for product in COUNTER_PRODUCTS}
    for unit in await prices.sellable_units(COMPANY_ID, None):
        base = counter.get(unit.sku)
        if base is None:
            continue
        if unit.is_base:
            await _set_missing(prices, lists["MOSTRADOR"], unit, base, actor)
        await _set_missing(
            prices, lists["MAYOREO"], unit, wholesale_price(base, unit.factor), actor
        )


async def _role_policies(session: Any, actor: uuid.UUID) -> None:
    from app.application.sales_discounts import SalesDiscountUseCases
    from app.domain.entities.sales_margin import DiscountPolicy
    from app.infrastructure.repositories.price_list_repository import (
        SqlAlchemyPriceListRepository,
    )
    from app.infrastructure.repositories.sales_discount_repository import (
        SqlAlchemySalesDiscountRepository,
    )

    discounts = SalesDiscountUseCases(
        SqlAlchemySalesDiscountRepository(session), SqlAlchemyPriceListRepository(session)
    )
    for role in await discounts.role_policies(COMPANY_ID):
        limits = POS_ROLE_POLICIES.get(role.role_name)
        if limits is not None and role.policy is None:
            await discounts.save_policy(COMPANY_ID, role.role_id, DiscountPolicy(*limits), actor)


async def seed() -> bool:
    from app.infrastructure.db.session import session_scope
    from app.infrastructure.models.user import User

    async with session_scope() as session:
        actor = await session.scalar(select(User.id).where(User.username == SUPER_ADMIN_USERNAME))
        if actor is None:
            print("[seed] Panadería: falta el superadministrador; se reintenta después.")
            return False
        product_ids = await _products(session)
    await _inventory_items(product_ids)
    await _valuation_opening()
    async with session_scope() as session:
        await _prices(session, actor)
        await _role_policies(session, actor)
    return True


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
