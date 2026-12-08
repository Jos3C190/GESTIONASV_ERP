"""CCF de un gasto de flota: solo el crédito fiscal entra al libro y los montos cuadran."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from app.core.exceptions import BusinessRuleError
from app.domain.entities.fiscal_books import (
    FleetFiscalDocument,
    PurchaseFiscalData,
    RentaPurchase,
    validate_fleet_fiscal,
)

D = Decimal
TODAY = date(2026, 12, 8)


def _ccf(**changes: object) -> FleetFiscalDocument:
    document = PurchaseFiscalData(
        issued_on=date(2026, 12, 7),
        document_class=1,
        document_type="03",
        number=" 4521 ",
        control_number=None,
        seal=None,
        supplier_name="Gasolinera  Los Próceres, S.A. de C.V.",
        supplier_id_type="nrc",
        supplier_id="123-4",
        renta=RentaPurchase(1, 2, 4, 2),
    )
    # 10 galones a $4.10: FOVIAL ($0.20) y COTRANS ($0.10) por galón van como no sujeto.
    base = FleetFiscalDocument(document=document, exempt=D("3.00"), taxed=D("33.63"), vat=D("4.37"))
    doc_changes = {k: v for k, v in changes.items() if k in PurchaseFiscalData.__dataclass_fields__}
    rest = {k: v for k, v in changes.items() if k not in doc_changes}
    return replace(base, document=replace(document, **doc_changes), **rest)  # type: ignore[arg-type]


def _code(error: pytest.ExceptionInfo[BusinessRuleError]) -> str:
    return error.value.code


def test_a_ccf_that_adds_up_to_the_fuel_load_is_normalized() -> None:
    clean = validate_fleet_fiscal(_ccf(), D("41.00"), TODAY)
    assert clean.document.number == "4521"
    assert clean.document.supplier_name == "Gasolinera Los Próceres, S.A. de C.V."
    assert clean.document.supplier_id == "1234"
    assert (clean.exempt, clean.taxed, clean.vat) == (D("3.00"), D("33.63"), D("4.37"))


def test_a_dte_ccf_needs_its_generation_code_control_number_and_seal() -> None:
    dte = _ccf(
        document_class=4,
        number="a1b2c3d4-0000-1111-2222-333344445555",
        control_number="dte-03-abcd1234-000000000000123",
        seal="2026ABCDEF",
    )
    clean = validate_fleet_fiscal(dte, D("41.00"), TODAY)
    assert clean.document.number == "A1B2C3D4-0000-1111-2222-333344445555"
    assert clean.document.control_number == "DTE-03-ABCD1234-000000000000123"
    with pytest.raises(BusinessRuleError) as error:
        validate_fleet_fiscal(
            replace(dte, document=replace(dte.document, seal=None)), D("41"), TODAY
        )
    assert _code(error) == "fiscal_purchase_seal_required"


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"document_type": "01"}, "fleet_fiscal_document_invalid"),
        ({"document_type": "05"}, "fleet_fiscal_document_invalid"),
        ({"document_class": 3, "document_type": "12"}, "fleet_fiscal_document_invalid"),
        ({"taxed": D("0"), "vat": D("0"), "exempt": D("41.00")}, "fleet_fiscal_taxed_required"),
        (
            {"exempt": D("-1.00"), "taxed": D("37.17"), "vat": D("4.83")},
            "fleet_fiscal_amount_invalid",
        ),
        ({"exempt": D("3.001")}, "fleet_fiscal_amount_invalid"),
        ({"vat": D("4.40"), "exempt": D("2.97")}, "fleet_fiscal_vat_invalid"),
        ({"exempt": D("2.00")}, "fleet_fiscal_total_mismatch"),
        ({"issued_on": date(2026, 12, 9)}, "fiscal_purchase_date_invalid"),
        ({"supplier_id_type": "nit"}, "fiscal_purchase_supplier_id_invalid"),
    ],
)
def test_rejected_documents(changes: dict[str, object], code: str) -> None:
    with pytest.raises(BusinessRuleError) as error:
        validate_fleet_fiscal(_ccf(**changes), D("41.00"), TODAY)
    assert _code(error) == code


def test_vat_may_differ_by_one_cent_from_the_rate() -> None:
    # Hay estaciones que redondean el IVA por línea: se acepta un centavo de diferencia.
    clean = validate_fleet_fiscal(_ccf(vat=D("4.38"), exempt=D("2.99")), D("41.00"), TODAY)
    assert clean.vat == D("4.38")
