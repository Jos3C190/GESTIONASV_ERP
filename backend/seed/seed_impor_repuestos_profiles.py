"""Expedientes completos de los empleados de Impor Repuestos (paso ``profiles``).

El tablero cuenta un expediente como completo con DUI, departamento, cargo y fecha de ingreso.
Los DUI son ficticios, con el formato y el dígito verificador de un DUI real.
"""

from __future__ import annotations

from sqlalchemy import select

from seed.impor_repuestos_data import COMPANY_ID

SOURCE = "seed_impor_repuestos.profiles"
#: Departamento de quienes la semilla del POS crea sin él.
POS_DEPARTMENT = "Ventas y Mostrador"


def dui(seed: int) -> str:
    """DUI ficticio ``########-#``: ocho dígitos y su dígito verificador (pesos 9 a 2, módulo 10)."""
    digits = f"0{seed % 10_000_000:07d}"
    total = sum(int(digit) * weight for digit, weight in zip(digits, range(9, 1, -1), strict=True))
    return f"{digits}-{(10 - total % 10) % 10}"


async def seed() -> bool:
    from app.infrastructure.db.session import session_scope
    from app.infrastructure.models.audit import AuditLog
    from app.infrastructure.models.employee import Department, Employee

    from seed.seed_impor_repuestos import impor_runtime

    async with impor_runtime() as runtime:
        actor_id = runtime.actor_id
    async with session_scope() as session:
        department = await session.scalar(
            select(Department.id).where(
                Department.company_id == COMPANY_ID, Department.name == POS_DEPARTMENT
            )
        )
        employees = (
            await session.scalars(
                select(Employee)
                .where(Employee.company_id == COMPANY_ID, Employee.deleted_at.is_(None))
                .order_by(Employee.employee_code)
            )
        ).all()
        changed = 0
        for number, employee in enumerate(employees, start=1):
            after: dict[str, str] = {}
            if employee.document_id is None:
                employee.document_id = dui(4_812_300 + number * 7_919)
                after["document_id"] = employee.document_id
            if employee.department_id is None and department is not None:
                employee.department_id = department
                after["department"] = POS_DEPARTMENT
            if not after:
                continue
            session.add(
                AuditLog(
                    user_id=actor_id,
                    company_id=COMPANY_ID,
                    action="UPDATE",
                    resource_type="employees",
                    resource_id=str(employee.id),
                    after_state=after,
                    status="success",
                    metadata_={"source": SOURCE},
                )
            )
            changed += 1
        await session.commit()
    print(f"[seed] Expedientes de empleados de Impor Repuestos: {changed} completados.")
    return True
