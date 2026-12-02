"""Resumen de facturación y cobro de cada pedido, para la lista de pedidos (UX de Ventas).

Responde lo primero que pregunta quien revisa pedidos: ¿ya está facturado? ¿ya lo pagaron? Toma el documento
vigente del pedido (factura o crédito fiscal no reemplazado) y su saldo: total a pagar menos notas de crédito,
retornos y cobros aplicados. Una sola consulta para toda la página.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

ZERO = Decimal("0")

_SUMMARY = text("""
    SELECT DISTINCT ON (d.sale_id)
           d.sale_id, d.document_type, d.status, d.control_number,
           COALESCE((d.dte_json->'resumen'->>'totalPagar')::numeric, d.total)
           - COALESCE((
               SELECT sum(COALESCE((n.dte_json->'resumen'->>'totalPagar')::numeric, n.total))
               FROM sales_fiscal_documents n
               WHERE n.company_id = d.company_id AND n.related_document_id = d.id
                 AND n.document_type = '05' AND n.status IN ('issued', 'simulated', 'contingency')
             ), 0)
           - COALESCE((
               SELECT sum(r.total) FROM sales_fiscal_returns r
               WHERE r.company_id = d.company_id AND r.document_id = d.id
                 AND r.status IN ('issued', 'simulated')
             ), 0)
           - COALESCE((
               SELECT sum(a.amount) FROM sales_receipt_applications a
               JOIN sales_receipts rc ON rc.company_id = a.company_id AND rc.id = a.receipt_id
               WHERE a.company_id = d.company_id AND a.document_id = d.id AND rc.status = 'issued'
             ), 0) AS balance
    FROM sales_fiscal_documents d
    WHERE d.company_id = :company AND d.sale_id = ANY(:ids)
      AND d.document_type IN ('01', '03') AND d.superseded_by_id IS NULL
    ORDER BY d.sale_id,
             (d.status IN ('failed', 'rejected', 'invalidated')),
             d.created_at DESC
""")


@dataclass(frozen=True, slots=True)
class OrderBilling:
    document_type: str
    document_status: str
    control_number: str | None
    #: Lo que falta cobrar del documento válido; ``None`` si el documento aún no es válido.
    balance: Decimal | None


async def order_billing(
    session: AsyncSession, company_id: uuid.UUID, sale_ids: list[uuid.UUID]
) -> dict[uuid.UUID, OrderBilling]:
    if not sale_ids:
        return {}
    rows = await session.execute(_SUMMARY, {"company": company_id, "ids": sale_ids})
    result: dict[uuid.UUID, OrderBilling] = {}
    for row in rows:
        valid = row.status in ("issued", "simulated", "contingency")
        result[row.sale_id] = OrderBilling(
            document_type=row.document_type,
            document_status=row.status,
            control_number=row.control_number,
            balance=max(Decimal(row.balance), ZERO) if valid else None,
        )
    return result
