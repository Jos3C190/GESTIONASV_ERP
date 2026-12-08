"""Un incidente guarda varias fotos o documentos del vehículo, en el orden en que se agregaron."""

from __future__ import annotations

import hashlib
from typing import Any

import pytest
from app.domain.ports.malware_scanner import ScanResult

from tests.e2e.test_documents import E2EScanner, _enable_fake_services
from tests.e2e.test_fleet_incidents_inspections import _incident, _setup
from tests.e2e.test_fleet_operations import _new_vehicle

pytestmark = pytest.mark.e2e

FLEET = "/api/v1/fleet"


async def _document(client: Any, admin: dict[str, str], base: str, name: str) -> str:
    categories = await client.get(f"{base}/documents/categories", headers=admin)
    report = next(item for item in categories.json() if item["code"] == "accident_report")
    payload = f"%PDF-1.7\n{name}".encode()
    initiated = await client.post(
        f"{base}/documents/uploads",
        headers=admin,
        json={
            "file_name": f"{name}.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(payload),
            "checksum_sha256": hashlib.sha256(payload).hexdigest(),
            "category_id": report["id"],
            "title": name,
        },
    )
    assert initiated.status_code == 201, initiated.text
    return str(initiated.json()["document_id"])


async def test_incident_keeps_several_documents_in_order(
    e2e_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _enable_fake_services(e2e_client, monkeypatch, E2EScanner(ScanResult(clean=True)))
    admin, _, base = await _setup(e2e_client)
    front = await _document(e2e_client, admin, base, "Foto frontal")
    side = await _document(e2e_client, admin, base, "Foto lateral")
    police = await _document(e2e_client, admin, base, "Parte policial")

    created = await e2e_client.post(
        f"{base}/incidents",
        headers=admin,
        json=_incident(document_ids=[front, side, front]),
    )
    assert created.status_code == 201, created.text
    assert [item["title"] for item in created.json()["documents"]] == [
        "Foto frontal",
        "Foto lateral",
    ]
    incident = created.json()["id"]

    edited = await e2e_client.patch(
        f"{base}/incidents/{incident}",
        headers=admin,
        json={"document_ids": [police, front]},
    )
    assert edited.status_code == 200, edited.text
    assert [item["id"] for item in edited.json()["documents"]] == [police, front]

    untouched = await e2e_client.patch(
        f"{base}/incidents/{incident}", headers=admin, json={"cost": "120.00"}
    )
    assert [item["id"] for item in untouched.json()["documents"]] == [police, front]

    listed = await e2e_client.get(f"{base}/incidents", headers=admin)
    assert [item["title"] for item in listed.json()[0]["documents"]] == [
        "Parte policial",
        "Foto frontal",
    ]

    cleared = await e2e_client.patch(
        f"{base}/incidents/{incident}", headers=admin, json={"document_ids": []}
    )
    assert cleared.json()["documents"] == []


async def test_incident_documents_must_belong_to_the_vehicle(
    e2e_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _enable_fake_services(e2e_client, monkeypatch, E2EScanner(ScanResult(clean=True)))
    admin, branch, base = await _setup(e2e_client)
    own = await _document(e2e_client, admin, base, "Foto")
    other = await _new_vehicle(e2e_client, admin, branch)

    foreign = await e2e_client.post(
        f"{FLEET}/vehicles/{other['id']}/incidents",
        headers=admin,
        json=_incident(document_ids=[own]),
    )
    assert foreign.status_code == 422, foreign.text
    assert foreign.json()["code"] == "receipt_document_invalid"

    too_many = await e2e_client.post(
        f"{base}/incidents", headers=admin, json=_incident(document_ids=[own] * 11)
    )
    assert too_many.status_code == 422, too_many.text

    created = await e2e_client.post(f"{base}/incidents", headers=admin, json=_incident())
    assert created.json()["documents"] == []
    nulled = await e2e_client.patch(
        f"{base}/incidents/{created.json()['id']}", headers=admin, json={"document_ids": None}
    )
    assert nulled.status_code == 422, nulled.text
