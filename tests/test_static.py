"""Tests for the stylesheets and scripts."""

from __future__ import annotations

import re

import pytest
from httpx import AsyncClient


@pytest.mark.parametrize("name", ["ui-styles.css", "app.css", "charts.js"])
async def test_static_file_is_served_and_revalidated(client: AsyncClient, name: str) -> None:
    response = await client.get(f"/static/{name}")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


async def test_library_is_loaded_before_the_app_styles(client: AsyncClient) -> None:
    """ui-styles.css declares the order of the cascade layers, so it has to come first."""
    html = (await client.get("/import/pdf")).text

    assert re.findall(r'href="/static/([^"]+)"', html) == ["ui-styles.css", "app.css"]
