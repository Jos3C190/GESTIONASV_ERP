"""Accesos de la demostración de Impor Repuestos: contraseñas del personal y PIN del supervisor.

La semilla crea a todos con una clave aleatoria que nadie conoce. Para presentar la demostración,
``SEED_IMPOR_CREDENTIALS_FILE`` apunta a un JSON fuera del repositorio con la forma::

    {"usuarios": {"caja.santarosa": "...", "carlos.reyes": "..."}, "pin_supervisor": "..."}

* Solo se tocan usuarios de la demostración (personal de la semilla, cajero y supervisor); un nombre
  ajeno en el archivo se ignora, así que el archivo no puede cambiar la clave de nadie más.
* La clave solo se reemplaza si no coincide con la guardada: repetir la siembra no cierra sesiones.
* El PIN del supervisor se define con la misma API que usa él (``PUT /pos/me/pin`` con su clave).

Sin archivo no hace nada: los accesos se restablecen desde Usuarios.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from sqlalchemy import func, select

from seed.impor_repuestos_data import (
    COMPANY_ID,
    EMPLOYEES,
    POS_CASHIER,
    POS_EXTRA_CASHIERS,
    POS_SUPERVISOR,
)

CREDENTIALS_ENV = "SEED_IMPOR_CREDENTIALS_FILE"
SOURCE = "seed_impor_repuestos_access"


def demo_usernames() -> frozenset[str]:
    """Usuarios que la semilla de Impor Repuestos crea (y los únicos que este paso toca)."""
    names = {item.username for item in EMPLOYEES if item.username}
    extra = {person.username for person in POS_EXTRA_CASHIERS}
    return frozenset({*names, *extra, POS_CASHIER.username, POS_SUPERVISOR.username})


def load_credentials(path: str | None) -> tuple[dict[str, str], str | None]:
    """(usuario → clave, PIN del supervisor) del archivo; vacío si no hay archivo."""
    if not path:
        return {}, None
    file = Path(path)
    if not file.is_file():
        return {}, None
    data = json.loads(file.read_text(encoding="utf-8"))
    allowed = demo_usernames()
    users = {
        str(name).strip().casefold(): str(password)
        for name, password in (data.get("usuarios") or {}).items()
        if str(name).strip().casefold() in allowed and str(password).strip()
    }
    pin = str(data.get("pin_supervisor") or "").strip() or None
    return users, pin


async def _passwords(session: Any, users: dict[str, str], actor_id: Any) -> int:
    from app.core.security import hash_password, verify_password
    from app.infrastructure.models.audit import AuditLog
    from app.infrastructure.models.organization import UserCompany
    from app.infrastructure.models.user import User

    changed = 0
    for username, password in users.items():
        user = await session.scalar(
            select(User)
            .join(UserCompany, UserCompany.user_id == User.id)
            .where(
                func.lower(User.username) == username,
                UserCompany.company_id == COMPANY_ID,
                User.deleted_at.is_(None),
            )
        )
        if user is None or verify_password(password, user.password_hash):
            continue
        user.password_hash = hash_password(password)
        user.failed_login_attempts = 0
        user.locked_until = None
        session.add(
            AuditLog(
                user_id=actor_id,
                company_id=COMPANY_ID,
                action="UPDATE",
                resource_type="users",
                resource_id=str(user.id),
                after_state={"username": user.username, "password": "restablecida"},
                status="success",
                metadata_={"source": SOURCE},
            )
        )
        changed += 1
    await session.commit()
    return changed


async def _pin(runtime: Any, password: str | None, pin: str | None) -> bool:
    """Define el PIN del supervisor si falta o no es el del archivo."""
    from app.core.security import verify_password
    from app.infrastructure.repositories.token_service import JwtTokenService

    if password is None or pin is None:
        return False
    [user] = await runtime.rows(
        "SELECT u.id, u.username, p.pin_hash FROM users u "
        "LEFT JOIN pos_supervisor_pins p ON p.user_id = u.id "
        "WHERE lower(u.username) = :u AND u.deleted_at IS NULL",
        u=POS_SUPERVISOR.username,
    )
    if user.pin_hash and verify_password(pin, user.pin_hash):
        return False
    token = JwtTokenService().issue_access_token(
        user_id=user.id, username=user.username, is_superuser=False
    )
    response = await runtime.client.put(
        "/api/v1/pos/me/pin",
        json={"password": password, "pin": pin},
        headers={"Authorization": f"Bearer {token}", "X-Company-ID": str(COMPANY_ID)},
    )
    if response.status_code != 204:
        raise RuntimeError(f"No se pudo definir el PIN del supervisor: {response.text[:300]}")
    return True


async def seed() -> bool:
    from app.infrastructure.db.session import session_scope

    from seed.seed_impor_repuestos import impor_runtime

    users, pin = load_credentials(os.environ.get(CREDENTIALS_ENV))
    if not users:
        print(f"[seed] Accesos de Impor Repuestos: sin {CREDENTIALS_ENV}; nada que cambiar.")
        return True
    async with impor_runtime() as runtime:
        async with session_scope() as session:
            changed = await _passwords(session, users, runtime.actor_id)
        pin_set = await _pin(runtime, users.get(POS_SUPERVISOR.username), pin)
    print(
        f"[seed] Accesos de Impor Repuestos: {changed} claves actualizadas"
        f"{' y PIN del supervisor definido' if pin_set else ''}."
    )
    return True
