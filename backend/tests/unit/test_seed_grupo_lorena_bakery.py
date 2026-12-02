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
