"""E2E: audit log — entries created on login, read-only, cursor pagination."""

from __future__ import annotations

import uuid

import pytest

from tests.e2e.conftest import seed_user

pytestmark = pytest.mark.e2e


async def _login_superadmin(e2e_client) -> dict:
    await seed_user(
        username="superadmin",
        email="superadmin@erp-system.dev",
        password="Cambio!Seguro2026",
        is_superuser=True,
    )
    r = await e2e_client.post(
        "/api/v1/auth/login", json={"login": "superadmin", "password": "Cambio!Seguro2026"}
    )
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_login_creates_audit_entry(e2e_client) -> None:
    await _login_superadmin(e2e_client)
    # Login again to get a fresh token (the first was consumed by _login_superadmin)
    r = await e2e_client.post(
        "/api/v1/auth/login", json={"login": "superadmin", "password": "Cambio!Seguro2026"}
    )
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = await e2e_client.get("/api/v1/audit-logs?limit=10", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) >= 1
    actions = {item["action"] for item in body["items"]}
    assert "LOGIN_SUCCESS" in actions


async def test_failed_login_creates_audit_entry(e2e_client) -> None:
    headers = await _login_superadmin(e2e_client)
    await seed_user(username="audituser", email="audituser@e.com")
    # Failed login
    await e2e_client.post("/api/v1/auth/login", json={"login": "audituser", "password": "wrong"})
    r = await e2e_client.get("/api/v1/audit-logs?limit=10&action=LOGIN_FAILED", headers=headers)
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) >= 1
    assert all(i["action"] == "LOGIN_FAILED" for i in items)
    assert all(i["status"] == "failure" for i in items)


async def test_audit_logs_require_permission(e2e_client) -> None:
    await seed_user(username="noaccess", email="noaccess@e.com")
    r = await e2e_client.post(
        "/api/v1/auth/login", json={"login": "noaccess", "password": "Strong!Passw0rd2026"}
    )
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = await e2e_client.get("/api/v1/audit-logs", headers=headers)
    assert r.status_code == 403


async def test_audit_logs_require_auth(e2e_client) -> None:
    r = await e2e_client.get("/api/v1/audit-logs")
    assert r.status_code == 401


async def test_audit_logs_pagination(e2e_client) -> None:
    headers = await _login_superadmin(e2e_client)
    for _ in range(3):
        await e2e_client.post(
            "/api/v1/auth/login",
            json={"login": "superadmin", "password": "Cambio!Seguro2026"},
        )
    r = await e2e_client.get("/api/v1/audit-logs?page=1&size=2", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) <= 2
    assert body["meta"]["pages"] >= 2
    assert body["meta"]["total"] >= 2

    r2 = await e2e_client.get("/api/v1/audit-logs?page=2&size=2", headers=headers)
    assert r2.status_code == 200
    ids_page1 = {i["id"] for i in body["items"]}
    ids_page2 = {i["id"] for i in r2.json()["items"]}
    assert not ids_page1.intersection(ids_page2)


async def test_audit_logs_filter_by_user(e2e_client) -> None:
    headers = await _login_superadmin(e2e_client)
    uid = await seed_user(username="filtered", email="filtered@e.com")
    # Login as that user to generate an entry
    await e2e_client.post(
        "/api/v1/auth/login", json={"login": "filtered", "password": "Strong!Passw0rd2026"}
    )
    r = await e2e_client.get(f"/api/v1/audit-logs?limit=10&user_id={uid}", headers=headers)
    assert r.status_code == 200
    items = r.json()["items"]
    assert all(i["user_id"] == uid for i in items)


async def test_audit_logs_no_write_endpoints(e2e_client) -> None:
    """Verify there are no POST/PUT/DELETE endpoints on /audit-logs."""
    headers = await _login_superadmin(e2e_client)
    r = await e2e_client.post("/api/v1/audit-logs", headers=headers, json={})
    assert r.status_code == 405  # Method Not Allowed
    r = await e2e_client.delete("/api/v1/audit-logs", headers=headers)
    assert r.status_code == 405


async def test_audit_logs_show_username_and_employee_name(e2e_client) -> None:
    """Cada evento trae el usuario y, en su empresa, el nombre del empleado vinculado."""
    from app.infrastructure.db.session import async_session_factory
    from app.infrastructure.models.audit import AuditLog
    from app.infrastructure.models.employee import Employee
    from sqlalchemy import select

    from tests.e2e.conftest import get_test_company_id

    headers = await _login_superadmin(e2e_client)
    uid = await seed_user(username="cajera.ana", email="cajera.ana@e.com")
    company_id = await get_test_company_id()
    async with async_session_factory() as session:
        # seed_user ya vincula al usuario con un empleado de la empresa de prueba.
        employee = await session.scalar(select(Employee).where(Employee.user_id == uuid.UUID(uid)))
        assert employee is not None
        employee.first_name, employee.last_name = "Ana", "Martínez"
        in_company = AuditLog(
            user_id=uid, company_id=company_id, action="UPDATE", resource_type="products"
        )
        without_company = AuditLog(user_id=uid, company_id=None, action="LOGOUT")
        session.add_all([in_company, without_company])
        await session.commit()
        in_company_id, without_company_id = str(in_company.id), str(without_company.id)

    r = await e2e_client.get(
        f"/api/v1/audit-logs?size=50&user_id={uid}&company_id={company_id}", headers=headers
    )
    assert r.status_code == 200
    item = next(i for i in r.json()["items"] if i["id"] == in_company_id)
    assert item["user_username"] == "cajera.ana"
    assert item["user_employee_name"] == "Ana Martínez"

    r = await e2e_client.get(f"/api/v1/audit-logs/{in_company_id}", headers=headers)
    assert r.status_code == 200
    assert r.json()["user_employee_name"] == "Ana Martínez"

    # Sin empresa no se busca el empleado: el vínculo con una empresa no se revela fuera de ella.
    r = await e2e_client.get(f"/api/v1/audit-logs/{without_company_id}", headers=headers)
    assert r.status_code == 200
    assert r.json()["user_username"] == "cajera.ana"
    assert r.json()["user_employee_name"] is None


async def test_audit_logs_without_user_have_no_actor(e2e_client) -> None:
    from app.infrastructure.db.session import async_session_factory
    from app.infrastructure.models.audit import AuditLog

    headers = await _login_superadmin(e2e_client)
    async with async_session_factory() as session:
        log = AuditLog(user_id=None, action="LOGIN_FAILED", status="failure")
        session.add(log)
        await session.commit()
        log_id = str(log.id)

    r = await e2e_client.get(f"/api/v1/audit-logs/{log_id}", headers=headers)
    assert r.status_code == 200
    assert r.json()["user_username"] is None
    assert r.json()["user_employee_name"] is None
