"""Fill the demo database of the e2e stack with invented securities.

Prices are computed, not random, and end today, so every run shows the same picture.
"""

from __future__ import annotations

import asyncio
import datetime
import math
from decimal import Decimal

from sqlalchemy import text

from app.config import get_settings
from app.database import build_engine, build_session_factory
from app.models.fx_rate import FxRate
from app.models.holding import Holding
from app.models.price_cache import PriceCache
from app.models.stock import Stock
from app.models.transaction import Transaction

TODAY = datetime.date.today()
DAYS = 760

# ticker, name, currency, asset type, shares held, first price, yearly drift
STOCKS = [
    ("ACME.DE", "Acme Industries AG", "EUR", "STOCK", "42", 80, 0.18),
    ("GLBX", "Globex Corporation", "USD", "STOCK", "15.5", 210, 0.09),
    ("WRLD.DE", "World Equity Index UCITS ETF 1C Acc", "EUR", "STOCK", "120", 95, 0.12),
    ("BTC-EUR", "Bitcoin EUR", "EUR", "CRYPTO", "0.08", 48000, 0.25),
    ("LOSS.DE", "Verlust & Söhne SE", "EUR", "STOCK", "60", 40, -0.3),
    # Many small positions, for the colours and the legend of the allocation chart
    *((f"SMALL{i:02}.DE", f"Small Position {i} AG", "EUR", "STOCK", "10", 20 + 5 * i, 0.04)
      for i in range(1, 5)),
    # Far below 1 %, whose labels Plotly would put around the ring
    *((f"DUST{i}.DE", f"Dust {i} AG", "EUR", "STOCK", "1", 6 * i, 0.04) for i in range(1, 8)),
    # Tracked without a price: shows N/A
    ("NOPRICE", "Unpriced Holdings Ltd", "USD", "STOCK", "7", None, 0),
    # Tracked but not held: can be added in the UI without asking Yahoo
    ("SPARE.DE", "Spare Parts AG", "EUR", "STOCK", None, 25, 0.05),
]


def _day(days_ago: int) -> datetime.datetime:
    day = TODAY - datetime.timedelta(days=days_ago)
    return datetime.datetime.combine(day, datetime.time(12), datetime.UTC)


async def main() -> None:
    engine = build_engine(get_settings())
    async with build_session_factory(engine)() as db:
        db.add(FxRate(currency="USD", rate=Decimal("1.10")))
        for index, (ticker, name, currency, kind, held, start, drift) in enumerate(STOCKS):
            stock = Stock(ticker=ticker, name=name, currency=currency, asset_type=kind)
            db.add(stock)
            await db.flush()
            if start is not None:
                for i in range(DAYS + 1):
                    wave = 0.06 * math.sin(i / 23 + index) + 0.02 * math.sin(i / 5)
                    price = start * (1 + drift * i / 365) * (1 + wave)
                    db.add(
                        PriceCache(
                            ticker=ticker,
                            date=TODAY - datetime.timedelta(days=DAYS - i),
                            close_price=Decimal(str(round(price, 4))),
                        )
                    )
            if held is None:
                continue
            shares = Decimal(held)
            db.add(Holding(stock_id=stock.id, quantity=shares))
            cost = Decimal(start or 10)
            common = {"stock_id": stock.id, "currency": currency, "source": "MANUAL"}
            # Buys twice, sells a part of it, ends with `held` shares
            db.add_all(
                [
                    Transaction(
                        **common, type="BUY", date=_day(DAYS - 20 - index * 9),
                        shares=shares, amount=shares * cost, fee=Decimal("9.90"),
                    ),
                    Transaction(
                        **common, type="BUY", date=_day(400 - index * 20), note="Savings plan",
                        shares=shares / 2, amount=shares / 2 * cost,
                    ),
                    Transaction(
                        **common, type="SELL", date=_day(200 - index * 5),
                        shares=shares / 2, amount=shares / 2 * cost, tax=Decimal("12.34"),
                    ),
                    Transaction(
                        **common, type="DIVIDEND", date=_day(90 - index * 4),
                        shares=Decimal("0"), amount=Decimal("31.50"),
                    ),
                ]
            )
        # Belongs to the backend, which shares the database in production
        await db.execute(
            text(
                "CREATE TABLE finance.account_balance "
                "(account_id int, balance_date date, amount numeric(18, 2), currency varchar(3))"
            )
        )
        await db.execute(
            text("INSERT INTO finance.account_balance VALUES (1, :day, 4321.09, 'EUR')"),
            {"day": TODAY - datetime.timedelta(days=10)},
        )
        await db.commit()
    await engine.dispose()


asyncio.run(main())
