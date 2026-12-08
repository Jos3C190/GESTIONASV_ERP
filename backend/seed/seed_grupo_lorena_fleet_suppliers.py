"""Proveedores de la flota de Grupo Lorena: la gasolinera y el taller, con su NIT y NRC.

Con ellos, al registrar una carga o el cierre de un servicio con CCF, el formulario propone el
proveedor tal como figura en el documento. No crea gastos: esos se registran en la demostración.
Se puede ejecutar varias veces: solo crea lo que falta.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.infrastructure.db.session import session_scope
from app.infrastructure.models.catalog import CountryModel
from app.infrastructure.models.supplier import SupplierModel
from app.infrastructure.models.supplier_master_data import SupplierTaxIdentifierModel
from sqlalchemy import func, select

from seed.seed_grupo_lorena import COMPANY_ID


@dataclass(frozen=True, slots=True)
class FleetSupplierSeed:
    code: str
    name: str
    legal_name: str
    address: str
    phone: str
    nit: str
    nrc: str


FLEET_SUPPLIERS: tuple[FleetSupplierSeed, ...] = (
    FleetSupplierSeed(
        code="FLOTA-GAS-01",
        name="Estación de Servicio Los Próceres",
        legal_name="Estación de Servicio Los Próceres, S.A. de C.V.",
        address="Bulevar de Los Próceres, San Salvador",
        phone="+503 2250-4100",
        nit="06140312150018",
        nrc="2456781",
    ),
    FleetSupplierSeed(
        code="FLOTA-TAL-01",
        name="Taller Automotriz Oriente",
        legal_name="Taller Automotriz Oriente, S.A. de C.V.",
        address="Carretera Panamericana, San Miguel",
        phone="+503 2661-7300",
        nit="12170805110027",
        nrc="1893204",
    ),
)


async def seed() -> bool:
    async with session_scope() as session:
        country = await session.scalar(
            select(CountryModel.id_country).where(func.upper(CountryModel.iso_code_2) == "SV")
        )
        if country is None:
            print("[seed] Proveedores de flota: falta el país El Salvador; se reintenta después.")
            return False
        for item in FLEET_SUPPLIERS:
            supplier = await session.scalar(
                select(SupplierModel).where(
                    SupplierModel.company_id == COMPANY_ID,
                    func.lower(SupplierModel.code) == item.code.casefold(),
                )
            )
            if supplier is None:
                supplier = SupplierModel(
                    company_id=COMPANY_ID,
                    code=item.code,
                    name=item.name,
                    legal_name=item.legal_name,
                    country_id=country,
                    address=item.address,
                    phone=item.phone,
                )
                session.add(supplier)
                await session.flush()
            existing = set(
                (
                    await session.scalars(
                        select(SupplierTaxIdentifierModel.identifier_type).where(
                            SupplierTaxIdentifierModel.supplier_id == supplier.id_supplier
                        )
                    )
                ).all()
            )
            for kind, value, primary in (("NIT", item.nit, True), ("NRC", item.nrc, False)):
                if kind not in existing:
                    session.add(
                        SupplierTaxIdentifierModel(
                            supplier_id=supplier.id_supplier,
                            country_id=country,
                            identifier_type=kind,
                            value=value,
                            normalized_value=value,
                            is_primary=primary,
                        )
                    )
    return True
