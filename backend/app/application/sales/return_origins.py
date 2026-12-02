"""Pedido y cliente de cada devolución, para la lista de devoluciones (UX de Ventas).

Quien revisa devoluciones necesita saber de quién son sin abrir cada pedido. Una sola consulta para toda la lista.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_ORIGINS = text("""
    SELECT s.id, s.code, c.name
    FROM sales s
    JOIN sales_customers c ON c.company_id = s.company_id AND c.id = s.customer_id
    WHERE s.company_id = :company AND s.id = ANY(:ids)
""")


@dataclass(frozen=True, slots=True)
class ReturnOrigin:
    sale_code: str
    customer_name: str


async def return_origins(
    session: AsyncSession, company_id: uuid.UUID, sale_ids: list[uuid.UUID]
) -> dict[uuid.UUID, ReturnOrigin]:
    if not sale_ids:
        return {}
    rows = await session.execute(_ORIGINS, {"company": company_id, "ids": list(set(sale_ids))})
    return {row.id: ReturnOrigin(row.code, row.name) for row in rows}
