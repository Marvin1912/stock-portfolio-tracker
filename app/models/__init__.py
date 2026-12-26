"""SQLAlchemy ORM models package.

Import all model modules here so Alembic's env.py can discover them
via ``Base.metadata`` after importing this package.
"""

from app.database import Base  # noqa: F401 — re-exported for Alembic
from app.models.fx_rate import FxRate  # noqa: F401
from app.models.holding import Holding  # noqa: F401
from app.models.price_cache import PriceCache  # noqa: F401
from app.models.report_read import ReportRead  # noqa: F401
from app.models.stock import Stock  # noqa: F401
from app.models.transaction import Transaction  # noqa: F401

__all__ = ["Base", "Stock", "Holding", "PriceCache", "FxRate", "ReportRead", "Transaction"]
