"""Which soil groups were assumed, not read from the soil data (ADR-097).

``soil_hsg.assumed`` is true for a polygon where SoilGrids has no data: its group is the
one of the nearest cell with data, or the one the operator gave (``soil.default_hsg``).
The rows imported before this revision do not tell the two apart, so they stay NULL and
the share of the assumed soil of a watershed is unknown until bootstrap step 5 runs
again.

The downgrade drops the column.

Revision ID: 008
Create Date: 2026-12-24
"""

from alembic import op

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the column ``assumed``."""
    op.execute("ALTER TABLE soil_hsg ADD COLUMN assumed BOOLEAN")
    op.execute(
        "COMMENT ON COLUMN soil_hsg.assumed IS 'True: no soil data there, the group is "
        "the nearest one or the operator''s; NULL: imported before revision 008.'"
    )


def downgrade() -> None:
    """Drop the column ``assumed``."""
    op.execute("ALTER TABLE soil_hsg DROP COLUMN assumed")
