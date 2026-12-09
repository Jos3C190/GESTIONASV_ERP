"""Network occupancy endpoint: scope and permission."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.e2e.test_purchase_orders import _headers, _reference_ids

pytestmark = pytest.mark.e2e

URL = "/api/v1/inventory/capacity/network-summary"


async def test_network_summary_for_the_company_and_a_branch(e2e_client: AsyncClient) -> None:
    company_id, branch_id, _warehouse, _product, _supplier, _currency = await _reference_ids()
    headers = await _headers(
        e2e_client, company_id=company_id, username="capacity-network", is_superuser=True
    )
    company = await e2e_client.get(URL, headers=headers)
    assert company.status_code == 200, company.text
    data = company.json()
    assert 0 <= data["measured"] <= data["warehouses"]
    assert data["attention"] <= data["measured"]
    if data["measured"] == 0:
        assert data["utilization_pct"] is None

    scoped = await e2e_client.get(URL, params={"branch_id": str(branch_id)}, headers=headers)
    assert scoped.status_code == 200, scoped.text
    assert scoped.json()["warehouses"] <= data["warehouses"]


async def test_network_summary_requires_capacity_permission(e2e_client: AsyncClient) -> None:
    company_id, *_rest = await _reference_ids()
    headers = await _headers(
        e2e_client, company_id=company_id, username="capacity-network-none", is_superuser=False
    )
    response = await e2e_client.get(URL, headers=headers)
    assert response.status_code == 403, response.text
