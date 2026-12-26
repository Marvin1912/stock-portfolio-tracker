"""Tests for the admin router."""

from __future__ import annotations

from httpx import AsyncClient


async def test_trigger_report_is_gone(client: AsyncClient) -> None:
    response = await client.post("/admin/trigger-report")

    assert response.status_code == 404
