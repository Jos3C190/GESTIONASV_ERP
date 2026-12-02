"""V6f: catálogo de panadería de la semilla."""

from __future__ import annotations

from decimal import Decimal

from seed.grupo_lorena_bakery_data import (
    BAKERY,
    POS_ROLE_POLICIES,
    SUPPLY_SKUS,
    box_measures,
    wholesale_check,
)
from seed.seed_data import FOLLOW_UPS


def test_bakery_prices_keep_the_target_margins() -> None:
    wholesale_check()
    assert len({product.sku for product in BAKERY}) == len(BAKERY)
    assert not {product.sku for product in BAKERY} & set(SUPPLY_SKUS)


def test_supplies_cover_the_catalog_seed() -> None:
    from pathlib import Path

    source = (Path(__file__).resolve().parents[2] / "seed" / "seed_catalog.py").read_text(
        encoding="utf-8"
    )
    for sku in SUPPLY_SKUS:
        assert f'"sku": "{sku}"' in source


def test_box_measures_and_role_caps() -> None:
    assert box_measures("PRD-PAN-101", Decimal("50")) == (Decimal("3.000"), Decimal("0.0200"))
    assert POS_ROLE_POLICIES["CAJERO"] == (Decimal("3"), Decimal("0"))
    keys = [step.key for step in FOLLOW_UPS]
    # El catálogo de panadería va después de precios y descuentos, y antes de las demostraciones.
    assert (
        keys.index("seed.grupo_lorena.sales_discounts")
        < keys.index("seed.grupo_lorena.pos_catalog")
        < keys.index("seed.grupo_lorena.operations")
    )


def test_month_plan_sells_only_bakery_within_the_baked_boxes() -> None:
    import random
    from collections import Counter
    from datetime import date

    from seed.grupo_lorena_bakery_data import BAKERY_BY_SKU
    from seed.seed_grupo_lorena_sales import (
        MONTH_BOXES,
        PACKS,
        SEED,
        build_plan,
        business_days,
    )

    assert set(PACKS) == set(BAKERY_BY_SKU) == set(MONTH_BOXES)
    days = business_days(date(2026, 11, 1), date(2026, 11, 30))
    orders, returns = build_plan(days, MONTH_BOXES, random.Random(SEED))
    used: Counter[str] = Counter()
    for order in orders:
        for line in order.lines:
            used[line.sku] += line.boxes
    for item in returns:
        if item.exchange_sku:
            used[item.exchange_sku] += 1
    assert orders
    assert all(used[sku] <= MONTH_BOXES[sku] for sku in used)
    assert set(used) <= set(BAKERY_BY_SKU)


def test_counter_products_split_the_till_filter() -> None:
    from seed.grupo_lorena_bakery_data import (
        COUNTER_BY_SKU,
        COUNTER_PRODUCTS,
        DRINKS,
        DRINKS_CATEGORY,
        SUBCATEGORY_DESCRIPTIONS,
    )
    from seed.seed_grupo_lorena_pos import DAILY_BOXES, DRINK_BOXES

    assert len(COUNTER_BY_SKU) == len(COUNTER_PRODUCTS) == len(BAKERY) + len(DRINKS)
    # La caja filtra por subcategoría: varias para que el filtro tenga sentido.
    assert {product.subcategory for product in COUNTER_PRODUCTS} == set(SUBCATEGORY_DESCRIPTIONS)
    # Lo horneado no se compra; las bebidas sí, y viven en su propia categoría.
    assert not any(product.purchasable for product in BAKERY)
    assert all(p.purchasable and p.category == DRINKS_CATEGORY for p in DRINKS)
    assert all(product.image_url for product in COUNTER_PRODUCTS)
    assert set(DAILY_BOXES) == {product.sku for product in BAKERY}
    assert set(DRINK_BOXES) == {product.sku for product in DRINKS}
