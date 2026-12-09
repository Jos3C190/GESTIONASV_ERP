"""Datos y reglas de la semilla de demostración de Impor Repuestos (sin base de datos)."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from app.api.v1.schemas.fleet import normalize_plate
from app.application.rbac.catalogue import ALL_PERMISSION_CODES
from seed import seed_impor_repuestos
from seed.impor_repuestos_data import (
    ACCOUNTING_ROLE,
    BRANCHES,
    CATEGORIES,
    CUSTOMERS,
    EMPLOYEES,
    FLEET_SUPPLIERS,
    HQ,
    PARTS,
    PHOTOS,
    POS_CASHIER,
    POS_SUPERVISOR,
    SALES_ROLE,
    SUPPLIERS,
    VEHICLES,
    supplier_for,
    wholesale_price,
)
from seed.seed_grupo_lorena_fleet import PLATE_2011
from seed.seed_impor_repuestos_access import demo_usernames, load_credentials
from seed.seed_impor_repuestos_fleet import fuel_days, fuel_fiscal
from seed.seed_impor_repuestos_operations import purchase_day, quantity_for
from seed.seed_impor_repuestos_sales import demo_days, retry_delay

TODAY = date(2026, 12, 8)
#: Clases de licencia de los tipos de vehículo de sistema que usa la flota (migración 0107).
LICENSE_CLASSES = {
    "pickup": {"particular", "liviana", "pesada", "pesada_t"},
    "dry_box": {"pesada", "pesada_t"},
    "motorcycle": {"motocicleta"},
}
PLATE_CLASS = {"pickup": "P", "dry_box": "C", "motorcycle": "M"}


def test_four_branches_with_santa_rosa_as_the_only_headquarters() -> None:
    assert [branch.code for branch in BRANCHES if branch.is_headquarters] == [HQ]
    assert len({branch.code for branch in BRANCHES}) == len(BRANCHES) == 4
    names = " ".join(branch.name for branch in BRANCHES)
    for city in ("Santa Rosa de Lima", "Usulután", "San Miguel", "La Unión"):
        assert city in names


def test_branch_coordinates_fall_inside_el_salvador() -> None:
    for branch in BRANCHES:
        assert 13.1 <= branch.latitude <= 14.5, branch.code
        assert -90.2 <= branch.longitude <= -87.6, branch.code


def test_role_permissions_exist_in_the_catalogue() -> None:
    for _name, _description, codes in (SALES_ROLE, ACCOUNTING_ROLE):
        assert set(codes) <= ALL_PERMISSION_CODES, set(codes) - ALL_PERMISSION_CODES


def test_staff_codes_and_usernames_are_unique() -> None:
    codes = [item.code for item in EMPLOYEES]
    users = [item.username for item in EMPLOYEES if item.username]
    users += [POS_CASHIER.username, POS_SUPERVISOR.username]
    assert len(set(codes)) == len(codes)
    assert len(set(users)) == len(users)
    branch_codes = {branch.code for branch in BRANCHES}
    assert all(item.branch in branch_codes for item in EMPLOYEES)


def test_every_branch_has_a_manager_and_a_seller() -> None:
    for branch in BRANCHES:
        roles = {item.role for item in EMPLOYEES if item.branch == branch.code and item.username}
        assert "GERENTE DE SUCURSAL" in roles, branch.code
        assert "VENDEDOR DE MOSTRADOR" in roles, branch.code


def test_parts_are_unique_priced_with_margin_and_classified() -> None:
    skus = [part.sku for part in PARTS]
    assert len(set(skus)) == len(skus)
    for part in PARTS:
        net_price = part.price / Decimal("1.13")
        assert net_price > part.cost, part.sku
        assert wholesale_price(part) <= part.price, part.sku
        assert part.category in CATEGORIES, part.sku
        assert part.subcategory in CATEGORIES[part.category][1], part.sku
        assert part.photo is None or part.photo in PHOTOS, part.sku
        assert part.pack > 0
        assert part.weight_kg > 0
        assert part.volume_m3 > 0


def test_every_category_with_parts_has_a_supplier() -> None:
    for category in {part.category for part in PARTS}:
        assert supplier_for(category) in SUPPLIERS


def test_suppliers_and_customers_have_unique_codes() -> None:
    suppliers = [item.code for item in (*SUPPLIERS, *FLEET_SUPPLIERS)]
    assert len(set(suppliers)) == len(suppliers)
    assert all(item.nit and item.nrc for item in (*SUPPLIERS, *FLEET_SUPPLIERS))
    customers = [item.code for item in CUSTOMERS]
    assert len(set(customers)) == len(customers)
    for customer in CUSTOMERS:
        if customer.kind == "taxpayer":
            assert customer.nrc, customer.code
            assert customer.activity, customer.code


def test_vehicles_have_valid_plates_drivers_and_license_classes() -> None:
    employees = {item.code: item for item in EMPLOYEES}
    plates = [vehicle.plate for vehicle in VEHICLES]
    assert len(set(plates)) == len(plates)
    for vehicle in VEHICLES:
        assert normalize_plate(vehicle.plate) == vehicle.plate
        match = PLATE_2011.match(vehicle.plate)
        assert match, vehicle.code
        assert match["cls"] == PLATE_CLASS[vehicle.kind], vehicle.code
        assert vehicle.license_class in LICENSE_CLASSES[vehicle.kind], vehicle.code
        driver = employees[vehicle.driver_code]
        assert driver.branch == vehicle.branch, vehicle.code


@pytest.mark.parametrize(("gallons", "price"), [("12.5", "3.92"), ("2.8", "4.15")])
def test_fuel_invoice_splits_contributions_taxed_base_and_vat(gallons: str, price: str) -> None:
    total, exempt, taxed, vat = fuel_fiscal(Decimal(gallons), Decimal(price))
    assert exempt + taxed + vat == total
    assert exempt == (Decimal(gallons) * Decimal("0.30")).quantize(Decimal("0.01"))
    assert abs(taxed * Decimal("0.13") - vat) <= Decimal("0.01")


def test_demo_days_cover_last_month_until_yesterday_without_sundays() -> None:
    sales = demo_days(TODAY)
    assert sales[0] == date(2026, 11, 3)
    assert sales[-1] == date(2026, 12, 7)
    assert all(day.weekday() != 6 for day in sales)
    fuel = fuel_days(TODAY, 4)
    assert fuel
    assert all(day < TODAY and day.weekday() != 6 for day in fuel)
    assert purchase_day(TODAY) == date(2026, 11, 2)
    assert purchase_day(TODAY) < sales[0]


def test_central_warehouse_receives_more_than_each_store() -> None:
    part = PARTS[0]
    assert quantity_for(part, central=True) > quantity_for(part, central=False) > 0
    assert quantity_for(part, central=False) % part.pack == 0


def test_retry_delay_follows_the_dte_service_message() -> None:
    message = "Límite de peticiones excedido (máximo 120 cada 60s). Reintenta en 9s."
    assert retry_delay(message) == 11
    assert retry_delay("otro error") == 22


def test_credentials_only_touch_demo_users(tmp_path: Path) -> None:
    file = tmp_path / "accesos.json"
    file.write_text(
        json.dumps(
            {
                "usuarios": {
                    "Caja.SantaRosa": "clave-uno",
                    "admin": "no-se-toca",
                    "carlos.reyes": "  ",
                },
                "pin_supervisor": "305918",
            }
        ),
        encoding="utf-8",
    )
    users, pin = load_credentials(str(file))
    assert users == {"caja.santarosa": "clave-uno"}
    assert pin == "305918"
    assert "admin" not in demo_usernames()
    assert load_credentials(None) == ({}, None)
    assert load_credentials(str(tmp_path / "no-existe.json")) == ({}, None)


def test_seed_is_opt_in_and_never_runs_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEED_DEMO_IMPOR", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "development")
    assert not seed_impor_repuestos.enabled()
    monkeypatch.setenv("SEED_DEMO_IMPOR", "true")
    assert seed_impor_repuestos.enabled()
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert not seed_impor_repuestos.enabled()


def test_impor_is_the_last_follow_up_and_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    from seed import seed_data

    step = seed_data.FOLLOW_UPS[-1]
    assert step.key == "seed.impor_repuestos"
    monkeypatch.delenv("SEED_DEMO_IMPOR", raising=False)
    assert step.enabled() is False


def test_extras_reference_existing_parts_customers_and_branches() -> None:
    from seed.impor_repuestos_data import PARTS_BY_SKU
    from seed.seed_impor_repuestos_extras import NEXT_PROMOTION, PROMOTIONS, QUOTATIONS, RETURNS

    branches = {branch.code for branch in BRANCHES}
    customers = {customer.code for customer in CUSTOMERS}
    keys = [quotation.key for quotation in QUOTATIONS]
    assert len(set(keys)) == len(keys)
    assert {quotation.outcome for quotation in QUOTATIONS} == {
        "issued",
        "accepted",
        "rejected",
        "draft",
    }
    for quotation in QUOTATIONS:
        assert quotation.branch in branches
        assert quotation.customer in customers
        assert all(sku in PARTS_BY_SKU for sku, _quantity in quotation.lines)
    for branch, sku, percent, _note in (*PROMOTIONS, NEXT_PROMOTION):
        assert branch in branches
        assert sku in PARTS_BY_SKU
        assert Decimal(0) < percent < Decimal(30)
    assert all(branch in branches for _key, branch, _reason in RETURNS)
