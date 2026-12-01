"""Datos del tiquete de 80 mm de una venta de caja (bloque V6d).

El tiquete es la factura (o el crédito fiscal) en formato de rollo: todo lo fiscal sale del JSON del DTE
tal como quedó emitido, nunca de los datos vigentes del emisor o del cliente. Lo propio de la caja
(cajero, caja, turno, pagos y vuelto) sale de la venta.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

from app.core.exceptions import ConflictError

#: Consulta pública de Hacienda que va en el QR (Manual Funcional 2.0).
PUBLIC_QUERY_URL = "https://admin.factura.gob.sv/consultaPublica"

#: Estados con versión legible: sellado, simulado, en contingencia (sin sello aún) o anulado después.
PRINTABLE_STATUSES = ("issued", "simulated", "contingency", "invalidated")

DOCUMENT_NAMES = {"01": "Factura", "03": "Comprobante de crédito fiscal"}


@dataclass(frozen=True, slots=True)
class TicketLine:
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount: Decimal
    total: Decimal


@dataclass(frozen=True, slots=True)
class TicketTotals:
    not_subject: Decimal
    exempt: Decimal
    taxed: Decimal
    discount: Decimal
    subtotal: Decimal
    vat: Decimal
    vat_withheld: Decimal
    vat_perceived: Decimal
    total: Decimal
    total_in_words: str


@dataclass(frozen=True, slots=True)
class TicketFiscal:
    document_type: str
    document_name: str
    status: str
    control_number: str
    generation_code: str
    seal: str | None
    issued_date: str
    issued_time: str
    environment: str
    qr_url: str | None
    contingency: bool
    issuer_name: str
    issuer_trade_name: str | None
    issuer_nit: str
    issuer_nrc: str
    issuer_activity: str
    issuer_address: str
    issuer_phone: str | None
    issuer_email: str | None
    receiver_name: str
    receiver_document: str | None
    receiver_nrc: str | None
    lines: tuple[TicketLine, ...]
    totals: TicketTotals


def _decimal(value: Any) -> Decimal:
    if value in (None, ""):
        return Decimal("0")
    return Decimal(str(value))


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def public_query_url(environment: str, generation_code: str, issued_date: str) -> str:
    query = urlencode({"ambiente": environment, "codGen": generation_code, "fechaEmi": issued_date})
    return f"{PUBLIC_QUERY_URL}?{query}"


def _vat(summary: dict[str, Any]) -> Decimal:
    """IVA del documento: la factura lo trae en ``totalIva``; el crédito fiscal, como tributo 20."""

    if summary.get("totalIva") is not None:
        return _decimal(summary["totalIva"])
    return sum(
        (
            _decimal(item.get("valor"))
            for item in summary.get("tributos") or []
            if item.get("codigo") == "20"
        ),
        Decimal("0"),
    )


def ticket_fiscal(
    dte_json: dict[str, Any] | None, *, status: str, seal: str | None
) -> TicketFiscal:
    """Lee del DTE emitido lo que lleva el tiquete. Sin JSON el documento aún se está emitiendo."""

    if status not in PRINTABLE_STATUSES:
        if status == "pending":
            raise ConflictError(
                "El documento aún se está emitiendo. Espera unos segundos e imprime de nuevo.",
                code="pos_ticket_not_ready",
            )
        raise ConflictError(
            "El documento no se emitió: no hay tiquete que imprimir. Avisa al supervisor.",
            code="pos_ticket_unavailable",
        )
    if not dte_json:
        raise ConflictError(
            "El documento aún se está emitiendo. Espera unos segundos e imprime de nuevo.",
            code="pos_ticket_not_ready",
        )
    ident = dte_json.get("identificacion") or {}
    issuer = dte_json.get("emisor") or {}
    receiver = dte_json.get("receptor") or {}
    summary = dte_json.get("resumen") or {}
    document_type = str(ident.get("tipoDte") or "")
    generation_code = str(ident.get("codigoGeneracion") or "")
    issued_date = str(ident.get("fecEmi") or "")
    environment = str(ident.get("ambiente") or "")
    address = issuer.get("direccion") or {}
    lines = tuple(
        TicketLine(
            description=str(item.get("descripcion") or ""),
            quantity=_decimal(item.get("cantidad")),
            unit_price=_decimal(item.get("precioUni")),
            discount=_decimal(item.get("montoDescu")),
            total=_decimal(item.get("ventaNoSuj"))
            + _decimal(item.get("ventaExenta"))
            + _decimal(item.get("ventaGravada")),
        )
        for item in dte_json.get("cuerpoDocumento") or []
    )
    simulated = status == "simulated"
    return TicketFiscal(
        document_type=document_type,
        document_name=DOCUMENT_NAMES.get(document_type, f"Documento {document_type}"),
        status=status,
        control_number=str(ident.get("numeroControl") or ""),
        generation_code=generation_code,
        seal=None if status == "contingency" else _text(seal),
        issued_date=issued_date,
        issued_time=str(ident.get("horEmi") or ""),
        environment=environment,
        qr_url=None
        if simulated or not generation_code
        else public_query_url(environment, generation_code, issued_date),
        contingency=status == "contingency" or ident.get("tipoContingencia") is not None,
        issuer_name=str(issuer.get("nombre") or ""),
        issuer_trade_name=_text(issuer.get("nombreComercial")),
        issuer_nit=str(issuer.get("nit") or ""),
        issuer_nrc=str(issuer.get("nrc") or ""),
        issuer_activity=str(issuer.get("descActividad") or ""),
        issuer_address=str(address.get("complemento") or ""),
        issuer_phone=_text(issuer.get("telefono")),
        issuer_email=_text(issuer.get("correo")),
        receiver_name=str(receiver.get("nombre") or "Consumidor final"),
        receiver_document=_text(receiver.get("nit") or receiver.get("numDocumento")),
        receiver_nrc=_text(receiver.get("nrc")),
        lines=lines,
        totals=TicketTotals(
            not_subject=_decimal(summary.get("totalNoSuj")),
            exempt=_decimal(summary.get("totalExenta")),
            taxed=_decimal(summary.get("totalGravada")),
            discount=_decimal(summary.get("totalDescu")),
            subtotal=_decimal(summary.get("subTotal")),
            vat=_vat(summary),
            vat_withheld=_decimal(summary.get("ivaRete1")),
            vat_perceived=_decimal(summary.get("ivaPerci1")),
            total=_decimal(summary.get("totalPagar")),
            total_in_words=str(summary.get("totalLetras") or ""),
        ),
    )
