"""convert the amounts of XML-imported trades to the gross value

Revision ID: e3f5a7b9c2d4
Revises: d2e4f6a8b1c3
Create Date: 2026-12-27 00:00:00.000000

The XML import used to store Portfolio Performance's settled amount: fees and
taxes included for a BUY, already deducted for a SELL.  They were then counted
a second time from their own columns (issue #154).  The import now stores the
gross value.  A re-import skips existing rows, so they are converted here.

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "e3f5a7b9c2d4"
down_revision: str | None = "d2e4f6a8b1c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "UPDATE finance.transaction SET amount = amount - fee - tax "
        "WHERE source = 'XML' AND type = 'BUY'"
    )
    op.execute(
        "UPDATE finance.transaction SET amount = amount + fee + tax "
        "WHERE source = 'XML' AND type = 'SELL'"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE finance.transaction SET amount = amount + fee + tax "
        "WHERE source = 'XML' AND type = 'BUY'"
    )
    op.execute(
        "UPDATE finance.transaction SET amount = amount - fee - tax "
        "WHERE source = 'XML' AND type = 'SELL'"
    )
