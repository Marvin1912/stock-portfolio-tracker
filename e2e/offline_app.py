"""The app without internet: Yahoo knows no security and has no prices.

This keeps the seeded prices, and makes the tests independent of the market.
"""

from __future__ import annotations

from app.main import app
from app.services import fx_service, price_service, stock_lookup

__all__ = ["app"]

stock_lookup._fetch_stock_info_sync = lambda ticker: None
price_service._fetch_history_sync = lambda ticker, start=None: {}
fx_service._fetch_rate_sync = lambda currency: None
