"""V6d: datos del tiquete leídos del DTE emitido."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.application.pos.ticket import public_query_url, ticket_fiscal
from app.core.exceptions import ConflictError

D = Decimal


def _dte(tipo: str = "01", **extra: object) -> dict:
    resumen: dict = {
        "totalNoSuj": 0,
        "totalExenta": 0,
        "totalGravada": 11.3,
        "totalDescu": 0.5,
        "subTotal": 11.3,
        "ivaRete1": 0,
        "totalPagar": 11.3,
        "totalLetras": "ONCE 30/100 USD",
    }
    if tipo == "01":
        resumen["totalIva"] = 1.3
    else:
        resumen["tributos"] = [{"codigo": "20", "descripcion": "IVA", "valor": 1.47}]
        resumen["ivaPerci1"] = 0
    return {
        "identificacion": {
            "tipoDte": tipo,
            "ambiente": "00",
            "numeroControl": "DTE-01-M001P001-000000000000001",
            "codigoGeneracion": "ABC-123",
            "fecEmi": "2026-12-01",
            "horEmi": "10:15:00",
            "tipoContingencia": None,
        },
        "emisor": {
            "nombre": "Panadería Lorena S.A. de C.V.",
            "nombreComercial": "Lorena",
            "nit": "06140101011010",
            "nrc": "1234567",
            "descActividad": "Panadería",
            "direccion": {"complemento": "Calle 1, San Salvador"},
            "telefono": "22222222",
            "correo": "ventas@example.com",
        },
        "receptor": {"nombre": "Cafetería El Trigal", "nit": "06141111111111", "nrc": "7654321"}
        if tipo == "03"
        else None,
        "cuerpoDocumento": [
            {
                "descripcion": "Pan francés",
                "cantidad": 5,
                "precioUni": 2.26,
                "montoDescu": 0.5,
                "ventaNoSuj": 0,
                "ventaExenta": 0,
                "ventaGravada": 10.8,
            }
        ],
        "resumen": resumen,
        **extra,
    }


def test_invoice_ticket_reads_the_issued_dte() -> None:
    ticket = ticket_fiscal(_dte(), status="issued", seal="2026SELLO")
    assert ticket.document_name == "Factura"
    assert ticket.seal == "2026SELLO"
    assert ticket.receiver_name == "Consumidor final"
    assert ticket.totals.vat == D("1.3")
    assert ticket.totals.total == D("11.3")
    assert ticket.lines[0].total == D("10.8")
    assert ticket.qr_url == public_query_url("00", "ABC-123", "2026-12-01")
    assert "codGen=ABC-123" in (ticket.qr_url or "")
    assert ticket.contingency is False


def test_tax_credit_vat_comes_from_tribute_20() -> None:
    ticket = ticket_fiscal(_dte("03"), status="issued", seal="S")
    assert ticket.document_name == "Comprobante de crédito fiscal"
    assert ticket.totals.vat == D("1.47")
    assert ticket.receiver_document == "06141111111111"
    assert ticket.receiver_nrc == "7654321"


def test_simulated_has_no_qr_and_contingency_has_no_seal() -> None:
    assert ticket_fiscal(_dte(), status="simulated", seal="SIM").qr_url is None
    pending_seal = ticket_fiscal(_dte(), status="contingency", seal=None)
    assert pending_seal.contingency is True
    assert pending_seal.seal is None


@pytest.mark.parametrize(
    ("status", "dte", "code"),
    [
        ("pending", None, "pos_ticket_not_ready"),
        ("issued", None, "pos_ticket_not_ready"),
        ("rejected", {"x": 1}, "pos_ticket_unavailable"),
        ("failed", None, "pos_ticket_unavailable"),
    ],
)
def test_no_ticket_without_a_document(status: str, dte: dict | None, code: str) -> None:
    with pytest.raises(ConflictError) as error:
        ticket_fiscal(dte, status=status, seal=None)
    assert error.value.code == code
