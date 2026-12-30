"""UI tests against the running stack, see e2e.sh.

They run in parallel, so tests which change the demo data must not get in the way of others.
"""

from __future__ import annotations

import datetime
import os
from pathlib import Path

import pytest
from conftest import DEMO, EMPTY
from playwright.sync_api import expect

FIXTURES = Path(os.environ.get("FIXTURES", "/fixtures"))
LAST_MONTH = datetime.date.today().replace(day=1) - datetime.timedelta(days=1)
PAGES = {
    "portfolio": "/",
    "stock": "/stocks/ACME.DE",
    "stock-no-price": "/stocks/NOPRICE",
    "earnings": "/earnings",
    "reports": "/reports",
    "report": f"/reports/{LAST_MONTH:%Y/%m}",
    "import-pdf": "/import/pdf",
    "import-xml": "/import/xml",
}
XML = """<?xml version="1.0" encoding="UTF-8"?>
<client>
  <version>69</version>
  <baseCurrency>EUR</baseCurrency>
  <securities>
    <security>
      <uuid>sec-1</uuid><name>Imported AG</name>
      <currencyCode>EUR</currencyCode><tickerSymbol>IMPRT.DE</tickerSymbol>
    </security>
  </securities>
  <accounts>
    <account>
      <uuid>acc-1</uuid><name>Cash</name><currencyCode>EUR</currencyCode>
      <transactions>
        <account-transaction>
          <uuid>tx-1</uuid><date>2026-01-05T00:00</date><currencyCode>EUR</currencyCode>
          <amount>1000000</amount><shares>0</shares><type>DEPOSIT</type>
        </account-transaction>
        <account-transaction>
          <uuid>tx-2</uuid><date>2026-02-05T00:00</date><currencyCode>EUR</currencyCode>
          <amount>1234</amount><shares>0</shares><type>DIVIDENDS</type>
          <security reference="../../../../../securities/security"/>
        </account-transaction>
      </transactions>
    </account>
  </accounts>
  <portfolios/>
</client>"""


def settled(locator):
    """Wait until htmx has attached its listeners to the element it has just inserted."""
    expect(locator).to_be_visible()
    expect(locator.page.locator(".htmx-settling")).to_have_count(0)
    return locator


@pytest.mark.parametrize("width", [1280, 390], ids=["desktop", "mobile"])
@pytest.mark.parametrize("data", ["demo", "empty"])
@pytest.mark.parametrize("name", PAGES)
def test_page_looks_like_the_frontend(open_page, shot, name, data, width):
    if data == "empty" and name.startswith("stock"):
        pytest.skip("There are no stocks in the empty database")
    page = open_page((DEMO if data == "demo" else EMPTY) + PAGES[name], width=width)

    style = page.evaluate(
        "(() => { const s = getComputedStyle(document.body);"
        " return [s.backgroundColor, s.color, s.fontFamily]; })()"
    )
    assert style == ["rgb(6, 8, 14)", "rgb(200, 212, 232)", "Outfit, sans-serif"]
    assert page.evaluate("document.fonts.check('16px Outfit')")
    assert page.evaluate("document.fonts.check('24px \"Material Icons\"')")
    # The page itself never scrolls sideways, only tables do inside their container
    assert page.evaluate(
        "(() => { const c = document.querySelector('.content');"
        " return c.scrollWidth <= c.clientWidth; })()"
    )
    shot(page, f"{name}-{data}-{width}")


def test_row_actions_fit_on_a_phone(open_page):
    page = open_page(DEMO, width=390)
    table = page.locator(".holdings .table-container")

    assert table.evaluate("e => e.scrollWidth <= e.clientWidth")


@pytest.mark.parametrize("width", [1280, 390], ids=["desktop", "mobile"])
def test_allocation_shows_every_position(open_page, width):
    page = open_page(DEMO, width=width)
    chart = page.locator("#allocation-chart")

    colors = chart.locator(".slice path.surface").evaluate_all(
        "slices => slices.map(s => s.style.fill)"
    )
    assert len(colors) >= 16
    assert len(set(colors)) == len(colors)
    # Plotly gives the scrollbar of the legend a size only if the legend is cut off
    assert chart.locator(".legend .scrollbar").evaluate("s => s.getBBox().height") == 0


def test_menu_navigates_and_closes(open_page, shot):
    page = open_page(DEMO)
    menu = page.get_by_role("navigation", name="Main")

    page.get_by_label("Open menu").click()
    expect(menu).to_be_visible()
    expect(menu.locator("[aria-current=page]")).to_contain_text("Portfolio")
    shot(page, "menu")
    page.keyboard.press("Escape")
    expect(menu).to_be_hidden()

    page.get_by_label("Open menu").click()
    menu.get_by_role("link", name="Reports").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Reports")


def test_year_picker_redraws_the_chart(open_page):
    page = open_page(DEMO)
    points = "document.getElementById('performance-chart').data[0].x.length"
    everything = page.evaluate(points)

    page.get_by_label("Year").select_option(index=1)

    page.wait_for_function(f"{points} < {everything}")


def test_unknown_ticker_shows_an_error(open_page, shot):
    page = open_page(EMPTY)
    page.get_by_role("button", name="Add First Holding").click()
    settled(page.locator("#ticker")).fill("NOPE")
    expect(page.locator("#wkn")).to_be_disabled()
    expect(page.locator("#ticker-hint")).to_contain_text("Ticker not found")
    page.locator("#quantity").fill("1")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("'NOPE' not found")
    shot(page, "add-holding-error")

    page.get_by_role("button", name="Cancel").click()
    expect(page.locator("#add-form-slot")).to_be_hidden()
    expect(page.get_by_text("No holdings yet")).to_be_visible()


def test_crypto_form(open_page, shot):
    page = open_page(DEMO)
    page.get_by_role("button", name="Add Crypto").click()
    settled(page.locator("#crypto-symbol")).fill("BTC")
    expect(page.locator("#crypto-hint")).to_contain_text("Bitcoin EUR")
    shot(page, "add-crypto")


def test_xml_preview(open_page, shot):
    page = open_page(DEMO + "/import/xml")
    page.locator("#file").set_input_files(
        {"name": "portfolio.xml", "mimeType": "text/xml", "buffer": XML.encode()}
    )
    expect(page.locator("#selected-file")).to_have_text("portfolio.xml")
    page.get_by_role("button", name="Upload & Preview").click()

    # Yahoo knows nothing here, so the security stays unresolved
    page.get_by_role("textbox", name="Ticker").fill("OTHER.DE")
    page.get_by_role("button", name="Check").click()
    expect(page.get_by_text('"OTHER.DE" not found')).to_be_visible()
    expect(page.get_by_role("button", name="Confirm Import")).to_be_disabled()

    page.locator("#tx-search").fill("dividends")
    expect(page.locator("#tx-filter-count")).to_have_text("1 of 2")
    expect(page.locator("#tx-table tbody tr:visible")).to_have_count(1)
    shot(page, "xml-preview")


def test_pdf_holdings_preview(open_page, shot):
    page = open_page(DEMO + "/import/pdf")
    page.locator("#file-input").set_input_files(FIXTURES / "sample_holdings.pdf")
    page.get_by_role("button", name="Upload & Preview").click()
    expect(page.get_by_text("Preview extracted holdings")).to_be_visible()
    shot(page, "pdf-preview")


def test_pdf_batch_import(open_page, shot):
    page = open_page(DEMO + "/import/pdf")
    page.locator("#file-input").set_input_files(
        [FIXTURES / "sample_comdirect_kauf.pdf", FIXTURES / "sample_ing_kauf.pdf"]
    )
    expect(page.locator("#selected-file > *")).to_have_count(2)
    page.get_by_role("button", name="Upload & Preview").click()
    expect(page.get_by_text("Batch overview")).to_be_visible()
    shot(page, "pdf-batch")
    page.get_by_role("button", name="Import Selected").click()
    expect(page.get_by_text("Import complete")).to_be_visible()
    shot(page, "pdf-batch-done")


def test_pdf_trade_import(open_page, shot):
    page = open_page(DEMO + "/import/pdf")
    page.locator("#file-input").set_input_files(FIXTURES / "sample_comdirect_kauf.pdf")
    page.get_by_role("button", name="Upload & Preview").click()
    page.locator("#ticker").fill("WRLD.DE")
    shot(page, "pdf-trade")
    page.get_by_role("button", name="Confirm Import").click()
    expect(page.get_by_text("Import complete")).to_be_visible()
    shot(page, "pdf-trade-done")


def test_add_edit_and_delete_holding(open_page, shot):
    page = open_page(DEMO)
    rows = page.locator("#holdings-tbody > tr")
    count = rows.count()

    page.get_by_role("button", name="Add Holding").click()
    settled(page.locator("#ticker")).fill("SPARE.DE")
    expect(page.locator("#ticker-hint")).to_contain_text("Spare Parts AG")
    page.locator("#quantity").fill("3")
    shot(page, "add-holding")
    page.get_by_role("button", name="Add", exact=True).click()

    expect(rows).to_have_count(count + 1)
    expect(page.locator("#holdings-tbody > td")).to_have_count(0)
    expect(page.locator("#add-form-slot")).to_be_hidden()
    row = rows.filter(has_text="SPARE.DE")
    expect(row).to_contain_text("€")

    row.get_by_label("Edit SPARE.DE").click()
    settled(row.get_by_label("Quantity")).fill("4")
    shot(page, "edit-holding")
    row.get_by_role("button", name="Save").click()
    settled(row.get_by_label("Edit SPARE.DE"))
    expect(row.locator("td").nth(1)).to_have_text("4")

    page.on("dialog", lambda dialog: dialog.accept())
    row.get_by_label("Delete SPARE.DE").click()
    expect(rows).to_have_count(count)
