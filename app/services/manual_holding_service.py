"""Books manual changes of a holding as transactions.

``holding`` is only a snapshot of the transactions, so a change written there
directly would be missing from all evaluations and lost on the next recompute.
"""

from __future__ import annotations

import datetime
import logging
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.holding import Holding
from app.models.stock import Stock
from app.models.transaction import (
    TX_SOURCE_MANUAL,
    TX_TYPE_BUY,
    TX_TYPE_SELL,
    Transaction,
)
from app.services import chart_cache
from app.services.fx_service import to_eur
from app.services.holdings_service import net_shares_by_stock, recompute_holdings
from app.services.price_service import ensure_prices_cached, get_latest_close

logger = logging.getLogger(__name__)


async def held_quantity(db: AsyncSession, stock_id: int) -> Decimal:
    """Return the number of shares currently shown as held."""
    result = await db.execute(
        select(func.coalesce(func.sum(Holding.quantity), 0)).where(
            Holding.stock_id == stock_id
        )
    )
    return Decimal(result.scalar_one())


async def set_holding_quantity(
    db: AsyncSession, stock: Stock, quantity: Decimal
) -> Holding | None:
    """Bring the position in *stock* to *quantity* shares.

    The difference to the booked transactions becomes a BUY or SELL at the
    latest close, so the change itself causes neither a gain nor a loss.
    Comparing with the transactions instead of the holding also gives holdings
    without any transactions, as created by earlier versions, their backing.

    Returns the resulting holding, or None if nothing is held any more.
    """
    net = (await net_shares_by_stock(db, [stock.id])).get(stock.id, Decimal("0"))
    delta = quantity - net

    if delta:
        db.add(
            Transaction(
                stock_id=stock.id,
                date=datetime.datetime.now(datetime.UTC),
                type=TX_TYPE_BUY if delta > 0 else TX_TYPE_SELL,
                shares=abs(delta),
                amount=await _market_value_eur(db, stock, abs(delta)),
                currency="EUR",
                fee=Decimal("0"),
                tax=Decimal("0"),
                note="Manual change",
                source=TX_SOURCE_MANUAL,
            )
        )
        await db.flush()

    await recompute_holdings(db, [stock.id])
    chart_cache.invalidate()

    result = await db.execute(select(Holding).where(Holding.stock_id == stock.id))
    return result.scalar_one_or_none()


async def _market_value_eur(db: AsyncSession, stock: Stock, shares: Decimal) -> Decimal:
    await ensure_prices_cached([stock.ticker], db)
    close = await get_latest_close(stock.ticker, db)
    if close is None:
        logger.warning("No price for %s, booking the manual change at 0 EUR.", stock.ticker)
        return Decimal("0")
    return to_eur(shares * close, stock.currency).quantize(Decimal("0.01"))
