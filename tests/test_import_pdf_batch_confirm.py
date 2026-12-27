"""Tests for the selection of the batch PDF confirmation."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient


@pytest.mark.parametrize(
    ("form", "imported"),
    [
        ({"token": "t"}, []),
        ({"token": "t", "selected": ["0", "2"]}, ["a.pdf", "c.pdf"]),
    ],
)
async def test_imports_only_selected_files(
    client: AsyncClient, form: dict[str, str | list[str]], imported: list[str]
) -> None:
    items = [
        SimpleNamespace(
            filename=name, parse_error=None, trade=None, pairs=[("AAPL", Decimal("1"))]
        )
        for name in ("a.pdf", "b.pdf", "c.pdf")
    ]
    import_holdings = AsyncMock(return_value=[("AAPL", Decimal("1"))])
    with (
        patch("app.routers.import_pdf.batch_pdf_cache") as cache,
        patch("app.routers.import_pdf._service.import_from_holdings", import_holdings),
    ):
        cache.get.return_value = SimpleNamespace(items=items)
        response = await client.post("/import/pdf/confirm-batch", data=form)

    assert response.status_code == 200
    assert [c.kwargs["source_file"] for c in import_holdings.await_args_list] == imported
