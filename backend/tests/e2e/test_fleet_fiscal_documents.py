"""CCF de los gastos de flota: se guarda con la carga, el taller o el costo, y sigue al gasto."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from app.application.fleet.costs import business_today
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.audit import AuditLog
from sqlalchemy import select, text

from tests.e2e.test_fleet_costs import _setup, _supplier

pytestmark = pytest.mark.e2e

REASON = {"reason": "Error de digitación"}


def ccf(**overrides: Any) -> dict[str, Any]:
    """CCF de imprenta por $41.00: FOVIAL y COTRANS ($3.00) van como no sujeto."""

    return {
        "issued_on": str(business_today()),
        "document_class": 1,
        "number": "4521",
        "supplier_name": "Gasolinera Los Próceres, S.A. de C.V.",
        "supplier_id_type": "nrc",
        "supplier_id": "123-4",
        "exempt": "3.00",
        "taxed": "33.63",
        "vat": "4.37",
        **overrides,
    }


def fuel(**overrides: Any) -> dict[str, Any]:
    return {
        "filled_at": datetime.now(UTC).isoformat(),
        "liters": "37.854",
        "total_amount": "41.00",
        "odometer_km": "2000.0",
        "full_tank": True,
        **overrides,
    }


async def _close_month(company_id: str, day: date) -> None:
    async with async_session_factory() as session:
        await session.execute(text("SET session_replication_role = replica"))
        await session.execute(
            text(
                "INSERT INTO fiscal_period_closes (company_id, period, closed_by_id) "
                "VALUES (:company, :period, gen_random_uuid())"
            ),
            {"company": company_id, "period": day.replace(day=1)},
        )
        await session.commit()


async def _open_month(company_id: str, day: date) -> None:
    async with async_session_factory() as session:
        await session.execute(
            text("DELETE FROM fiscal_period_closes WHERE company_id = :company AND period = :p"),
            {"company": company_id, "p": day.replace(day=1)},
        )
        await session.commit()


async def test_a_fuel_load_keeps_its_ccf_and_the_audit_names_it(e2e_client: Any) -> None:
    admin, _, base = await _setup(e2e_client)
    station = await _supplier(admin["X-Company-ID"], "Gasolinera Los Próceres")
    saved = await e2e_client.post(
        f"{base}/fuel-logs", headers=admin, json=fuel(supplier_id=station, fiscal_document=ccf())
    )
    assert saved.status_code == 201, saved.text
    document = saved.json()["fiscal_document"]
    assert document["document_type"] == "03"
    assert document["supplier_id"] == "1234"
    assert (document["exempt"], document["taxed"], document["vat"]) == ("3.00", "33.63", "4.37")

    listing = (await e2e_client.get(f"{base}/fuel-logs", headers=admin)).json()
    assert listing["items"][0]["fiscal_document"]["number"] == "4521"

    async with async_session_factory() as session:
        entry = await session.scalar(
            select(AuditLog)
            .where(AuditLog.action == "FUEL_LOG", AuditLog.resource_id == base.rsplit("/", 1)[1])
            .order_by(AuditLog.created_at.desc())
        )
    assert entry is not None
    assert entry.after_state["ccf"] == "4521"


@pytest.mark.parametrize(
    ("document", "code"),
    [
        (ccf(exempt="2.00"), "fleet_fiscal_total_mismatch"),
        (ccf(vat="4.50", exempt="2.87"), "fleet_fiscal_vat_invalid"),
        (ccf(issued_on=str(business_today() + timedelta(days=1))), "fiscal_purchase_date_invalid"),
        (ccf(document_class=4), "fiscal_purchase_generation_code_invalid"),
    ],
)
async def test_a_ccf_that_does_not_add_up_saves_nothing(
    e2e_client: Any, document: dict[str, Any], code: str
) -> None:
    admin, _, base = await _setup(e2e_client)
    refused = await e2e_client.post(
        f"{base}/fuel-logs", headers=admin, json=fuel(fiscal_document=document)
    )
    assert refused.status_code == 422, refused.text
    assert refused.json()["code"] == code
    listing = (await e2e_client.get(f"{base}/fuel-logs", headers=admin)).json()
    assert listing["items"] == []


async def test_only_a_ccf_is_accepted(e2e_client: Any) -> None:
    admin, _, base = await _setup(e2e_client)
    # Una factura de consumidor final o una declaración de mercancías no da crédito en flota.
    for document in (ccf(document_class=3), ccf(document_type="01", document_class=2)):
        refused = await e2e_client.post(
            f"{base}/fuel-logs", headers=admin, json=fuel(fiscal_document=document)
        )
        assert refused.status_code == 422, refused.text


async def test_workshop_and_other_costs_carry_their_ccf(e2e_client: Any) -> None:
    admin, _, base = await _setup(e2e_client)
    order = await e2e_client.post(
        f"{base}/maintenance-orders",
        headers=admin,
        json={"kind": "preventive", "title": "Cambio de aceite", "workshop": "Taller Central"},
    )
    order_url = f"{base}/maintenance-orders/{order.json()['id']}"
    assert (await e2e_client.post(f"{order_url}/start", headers=admin)).status_code == 200
    # $113.00 = $100.00 gravado + $13.00 de IVA.
    service = ccf(number="88", exempt="0.00", taxed="100.00", vat="13.00")
    done = await e2e_client.post(
        f"{order_url}/complete",
        headers=admin,
        json={"odometer_km": "2100.0", "cost": "113.00", "fiscal_document": service},
    )
    assert done.status_code == 200, done.text
    assert done.json()["fiscal_document"]["taxed"] == "100.00"
    orders = (await e2e_client.get(f"{base}/maintenance-orders", headers=admin)).json()
    assert orders[0]["fiscal_document"]["number"] == "88"

    cost = await e2e_client.post(
        f"{base}/costs",
        headers=admin,
        json={
            "category": "washing",
            "incurred_on": str(business_today()),
            "amount": "11.30",
            "fiscal_document": ccf(number="9", exempt="0.00", taxed="10.00", vat="1.30"),
        },
    )
    assert cost.status_code == 201, cost.text
    assert cost.json()["fiscal_document"]["vat"] == "1.30"


async def test_correcting_a_load_moves_the_ccf_and_a_closed_month_keeps_it(
    e2e_client: Any,
) -> None:
    admin, _, base = await _setup(e2e_client)
    company = admin["X-Company-ID"]
    log = await e2e_client.post(
        f"{base}/fuel-logs", headers=admin, json=fuel(fiscal_document=ccf())
    )
    assert log.status_code == 201, log.text

    corrected = await e2e_client.put(
        f"{base}/fuel-logs/{log.json()['id']}",
        headers=admin,
        json={**fuel(liters="38.000", fiscal_document=ccf(number="4522")), **REASON},
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["fiscal_document"]["number"] == "4522"

    # El CCF de la carga anulada queda con ella, fuera del libro; la carga nueva lleva el suyo.
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT f.document_number, l.voided_at IS NULL FROM fleet_fiscal_documents f "
                    "JOIN fleet_fuel_logs l ON l.id = f.fuel_log_id WHERE f.company_id = :company "
                    "AND l.id IN (:old, :new)"
                ),
                {
                    "company": company,
                    "old": uuid.UUID(log.json()["id"]),
                    "new": uuid.UUID(corrected.json()["id"]),
                },
            )
        ).all()
    assert sorted(rows) == [("4521", False), ("4522", True)]

    # Con el mes del CCF cerrado, la carga no se anula ni se corrige.
    await _close_month(company, business_today())
    try:
        blocked = await e2e_client.post(
            f"{base}/fuel-logs/{corrected.json()['id']}/void", headers=admin, json=REASON
        )
        assert blocked.status_code == 422, blocked.text
        assert blocked.json()["code"] == "fiscal_period_closed"
        new_ccf = await e2e_client.post(
            f"{base}/costs",
            headers=admin,
            json={
                "category": "toll",
                "incurred_on": str(business_today()),
                "amount": "11.30",
                "fiscal_document": ccf(number="10", exempt="0.00", taxed="10.00", vat="1.30"),
            },
        )
        assert new_ccf.status_code == 422, new_ccf.text
        assert new_ccf.json()["code"] == "fiscal_period_closed"
    finally:
        await _open_month(company, business_today())
    voided = await e2e_client.post(
        f"{base}/fuel-logs/{corrected.json()['id']}/void", headers=admin, json=REASON
    )
    assert voided.status_code == 200, voided.text


async def test_the_purchase_book_and_annex_take_the_fleet_ccf(e2e_client: Any) -> None:
    admin, _, base = await _setup(e2e_client)
    suffix = uuid.uuid4().hex[:6].upper()
    kept, voided = f"C{suffix}", f"V{suffix}"
    log = await e2e_client.post(
        f"{base}/fuel-logs", headers=admin, json=fuel(fiscal_document=ccf(number=kept))
    )
    assert log.status_code == 201, log.text
    gone = await e2e_client.post(
        f"{base}/costs",
        headers=admin,
        json={
            "category": "washing",
            "incurred_on": str(business_today()),
            "amount": "11.30",
            "fiscal_document": ccf(number=voided, exempt="0.00", taxed="10.00", vat="1.30"),
        },
    )
    assert gone.status_code == 201, gone.text
    void = await e2e_client.post(
        f"{base}/costs/{gone.json()['id']}/void", headers=admin, json=REASON
    )
    assert void.status_code == 200, void.text

    month = await e2e_client.get(f"/api/v1/fiscal-books/{business_today():%Y-%m}", headers=admin)
    assert month.status_code == 200, month.text
    body = month.json()
    lines = [line for line in body["purchase_book"] if line["document_number"] in (kept, voided)]
    assert [line["document_number"] for line in lines] == [kept]
    [line] = lines
    assert (line["internal_exempt"], line["internal_taxed"], line["vat"]) == (
        "3.00",
        "33.63",
        "4.37",
    )
    assert line["registry"] == "1234"
    annex = next(annex for annex in body["annexes"] if annex["key"] == "anexo3")
    [row] = [row for row in annex["rows"] if row[3] == kept]
    # Exento interno, gravado interno, IVA y total sin IVA (manual F-07 V14, anexo de compras).
    assert (row[6], row[9], row[13], row[14]) == ("3.00", "33.63", "4.37", "36.63")
