"""Una falla de la inspección guarda varias fotos, en el orden en que se tomaron."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.media import MediaAsset
from sqlalchemy import select

from tests.e2e.test_fleet_incidents_inspections import _answers, _items, _setup

pytestmark = pytest.mark.e2e


async def _photo(company_id: str) -> str:
    url = f"https://res.cloudinary.com/demo/image/upload/{uuid.uuid4().hex}.jpg"
    async with async_session_factory() as session:
        session.add(
            MediaAsset(
                company_id=uuid.UUID(company_id),
                purpose="vehicle_image",
                public_id=url.rsplit("/", 1)[-1],
                secure_url=url,
                format="jpg",
                bytes=1024,
                width=800,
                height=600,
                status="staged",
            )
        )
        await session.commit()
    return url


async def test_failure_keeps_several_photos(e2e_client: Any) -> None:
    admin, _, base = await _setup(e2e_client)
    items = await _items(e2e_client, admin)
    mirrors = next(item for item in items if not item["is_critical"])
    near, far = await _photo(admin["X-Company-ID"]), await _photo(admin["X-Company-ID"])
    answers = _answers(items, failing=mirrors["name"])
    failing = next(answer for answer in answers if answer["item_id"] == mirrors["id"])
    failing["photo_urls"] = [near, far, near]

    saved = await e2e_client.post(f"{base}/inspections", headers=admin, json={"results": answers})
    assert saved.status_code == 201, saved.text
    result = next(item for item in saved.json()["results"] if not item["passed"])
    assert result["photo_urls"] == [near, far]
    assert all(item["photo_urls"] == [] for item in saved.json()["results"] if item["passed"])

    async with async_session_factory() as session:
        for url in (near, far):
            asset = await session.scalar(select(MediaAsset).where(MediaAsset.secure_url == url))
            assert asset is not None
            assert asset.status == "active"
            assert asset.owner_type == "fleet_inspection_result"


async def test_failure_takes_at_most_five_photos(e2e_client: Any) -> None:
    admin, _, base = await _setup(e2e_client)
    items = await _items(e2e_client, admin)
    answers = _answers(items)
    answers[0]["photo_urls"] = [f"https://example.com/foto-{index}.jpg" for index in range(6)]
    response = await e2e_client.post(
        f"{base}/inspections", headers=admin, json={"results": answers}
    )
    assert response.status_code == 422, response.text
