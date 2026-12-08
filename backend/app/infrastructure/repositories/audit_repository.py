"""SQLAlchemy AuditRepository — append-only (add + list only, no update/delete).

The architectural enforcement of append-only is twofold:
1. This class deliberately does NOT implement update() or delete() methods.
2. The API layer does not expose any UPDATE/DELETE endpoint for audit logs.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.audit import AuditLog as DomainLog
from app.infrastructure.models.audit import AuditLog as ORMLog
from app.infrastructure.models.employee import Employee
from app.infrastructure.models.user import User


def _to_domain(
    orm: ORMLog, username: str | None = None, employee_name: str | None = None
) -> DomainLog:
    return DomainLog(
        id=orm.id,
        user_id=orm.user_id,
        company_id=orm.company_id,
        branch_id=orm.branch_id,
        action=orm.action,
        resource_type=orm.resource_type,
        resource_id=orm.resource_id,
        before_state=orm.before_state,
        after_state=orm.after_state,
        ip_address=orm.ip_address,
        user_agent=orm.user_agent,
        status=orm.status,
        metadata=orm.metadata_,
        created_at=orm.created_at,
        user_username=username,
        user_employee_name=employee_name,
    )


def _select_with_actor() -> Any:
    """El evento con el usuario y su empleado en la empresa del evento.

    El usuario se muestra aunque esté en la papelera: la bitácora es histórica.
    El empleado se busca solo en la empresa del evento para no revelar el
    vínculo con otra empresa; un usuario tiene a lo sumo un empleado vigente.
    """
    employee_name = Employee.first_name + " " + Employee.last_name
    return (
        select(ORMLog, User.username, employee_name)
        .outerjoin(User, User.id == ORMLog.user_id)
        .outerjoin(
            Employee,
            and_(
                Employee.user_id == ORMLog.user_id,
                Employee.company_id == ORMLog.company_id,
                Employee.deleted_at.is_(None),
            ),
        )
    )


class SqlAlchemyAuditRepository:
    """Append-only: only add() and list() exist. No update/delete."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, log: DomainLog) -> DomainLog:
        orm = ORMLog(
            user_id=log.user_id,
            company_id=log.company_id,
            branch_id=log.branch_id,
            action=log.action,
            resource_type=log.resource_type,
            resource_id=log.resource_id,
            before_state=log.before_state,
            after_state=log.after_state,
            ip_address=log.ip_address,
            user_agent=log.user_agent,
            status=log.status,
            metadata_=log.metadata,
        )
        self._session.add(orm)
        await self._session.flush()
        return _to_domain(orm)

    async def get_by_id(self, log_id: uuid.UUID) -> DomainLog | None:
        result = await self._session.execute(_select_with_actor().where(ORMLog.id == log_id))
        row = result.one_or_none()
        return _to_domain(row[0], row[1], row[2]) if row is not None else None

    @staticmethod
    def _build_conditions(
        *,
        user_id: uuid.UUID | None = None,
        company_id: uuid.UUID | None = None,
        branch_id: uuid.UUID | None = None,
        action: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        status: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[Any]:
        conditions: list[Any] = []
        if user_id is not None:
            conditions.append(ORMLog.user_id == user_id)
        if company_id is not None:
            conditions.append(ORMLog.company_id == company_id)
        if branch_id is not None:
            conditions.append(ORMLog.branch_id == branch_id)
        if action is not None:
            conditions.append(ORMLog.action == action)
        if resource_type is not None:
            conditions.append(ORMLog.resource_type == resource_type)
        if resource_id is not None:
            conditions.append(ORMLog.resource_id == resource_id)
        if status is not None:
            conditions.append(ORMLog.status == status)
        if start_date is not None:
            conditions.append(ORMLog.created_at >= start_date)
        if end_date is not None:
            conditions.append(ORMLog.created_at <= end_date)
        return conditions

    async def list(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        user_id: uuid.UUID | None = None,
        company_id: uuid.UUID | None = None,
        branch_id: uuid.UUID | None = None,
        action: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        status: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> tuple[Sequence[DomainLog], bool]:
        """Paginated by offset/limit over (created_at DESC, id DESC)."""
        conditions = self._build_conditions(
            user_id=user_id,
            company_id=company_id,
            branch_id=branch_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            status=status,
            start_date=start_date,
            end_date=end_date,
        )

        stmt = _select_with_actor()
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = stmt.order_by(ORMLog.created_at.desc(), ORMLog.id.desc()).offset(offset).limit(limit)

        result = await self._session.execute(stmt)
        rows = result.all()
        return [_to_domain(orm, username, name) for orm, username, name in rows], False

    async def count(
        self,
        *,
        user_id: uuid.UUID | None = None,
        company_id: uuid.UUID | None = None,
        branch_id: uuid.UUID | None = None,
        action: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        status: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> int:
        conditions = self._build_conditions(
            user_id=user_id,
            company_id=company_id,
            branch_id=branch_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            status=status,
            start_date=start_date,
            end_date=end_date,
        )

        stmt = select(func.count(ORMLog.id))
        if conditions:
            stmt = stmt.where(*conditions)
        return int((await self._session.execute(stmt)).scalar_one())


def or_clause(*conditions: Any) -> Any:
    """Build an OR clause from conditions (SQLAlchemy 2.0 style)."""
    from sqlalchemy import or_

    return or_(*conditions)
