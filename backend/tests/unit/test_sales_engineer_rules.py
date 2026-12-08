"""Pedido del ingeniero: promociones por sucursal y salida con unidades completas."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from app.application.sales.deliveries import SalesDeliveryService
from app.core.exceptions import BusinessRuleError, ConflictError
from app.domain.entities.sales_margin import (
    BranchPromotion,
    require_no_overlap,
    require_promotion,
)

D = Decimal
TODAY = date(2026, 11, 24)


def promo(start: date, end: date | None, *, ended: bool = False) -> BranchPromotion:
    return BranchPromotion(
        id=uuid.uuid4(),
        company_id=uuid.uuid4(),
        branch_id=uuid.uuid4(),
        product_id=1,
        discount_percent=D("10"),
        valid_from=start,
        valid_to=end,
        ended=ended,
    )


def test_promotion_covers_its_days_until_it_ends() -> None:
    current = promo(date(2026, 11, 20), date(2026, 11, 30))
    assert current.covers(TODAY)
    assert not current.covers(date(2026, 12, 1))
    assert promo(TODAY, None).covers(date(2027, 6, 1))
    assert not promo(date(2026, 11, 20), None, ended=True).covers(TODAY)


@pytest.mark.parametrize(
    ("percent", "start", "end", "code"),
    [
        ("0", TODAY, None, "sales_promotion_percent_invalid"),
        ("100", TODAY, None, "sales_promotion_percent_invalid"),
        ("10", date(2026, 11, 23), None, "sales_promotion_backdated"),
        ("10", TODAY, date(2026, 11, 23), "sales_promotion_validity_invalid"),
    ],
)
def test_promotion_rules(percent: str, start: date, end: date | None, code: str) -> None:
    with pytest.raises(BusinessRuleError) as error:
        require_promotion(D(percent), start, end, TODAY)
    assert error.value.code == code


def test_general_list_only_promotion_skips_customers_with_own_list() -> None:
    open_to_all = promo(date(2026, 12, 1), None)
    assert open_to_all.applies_to(default_list=True)
    assert open_to_all.applies_to(default_list=False)

    general_only = replace(open_to_all, general_list_only=True)
    assert general_only.applies_to(default_list=True)
    assert not general_only.applies_to(default_list=False)


def test_one_promotion_per_product_and_branch_per_day() -> None:
    existing = [promo(date(2026, 11, 20), date(2026, 11, 30))]
    require_no_overlap(existing, date(2026, 12, 1), None)
    require_no_overlap([promo(date(2026, 11, 20), None, ended=True)], TODAY, None)
    with pytest.raises(ConflictError) as error:
        require_no_overlap(existing, date(2026, 11, 25), date(2026, 12, 5))
    assert error.value.code == "sales_promotion_overlap"
    with pytest.raises(ConflictError):
        require_no_overlap([promo(date(2026, 12, 10), None)], TODAY, None)


def unit(quantity: str) -> dict[str, object]:
    return {"handling_unit_id": uuid.uuid4(), "quantity_base": D(quantity)}


def test_pending_is_covered_exactly_taking_part_of_the_last_box() -> None:
    pick = SalesDeliveryService._quantities_for_pending
    boxes = [unit("3"), unit("2"), unit("5")]

    def assigned(pending: str) -> list[D]:
        return [u["assigned_quantity_base"] for u in pick(D(pending), boxes)]

    assert assigned("5") == [D("3"), D("2")]
    # La última caja puede entregarse en parte (entregas parciales, 05/12/2026).
    assert assigned("2") == [D("2")]
    assert assigned("2.5") == [D("2.5")]
    assert assigned("7") == [D("3"), D("2"), D("2")]
    # Si todo el inventario no cubre la línea, no se asigna nada automáticamente.
    assert pick(D("11"), boxes) == []
