"""Delete the PMAXTP depths: Hydrograf holds no precipitation data (ADR-099).

``precipitation_data`` held the precipitation quantiles of a grid of points that step 6
of the bootstrap downloaded (source ``IMGW_PMAXTP``), from which the API computed the
design depth of a hydrograph (ADR-069). The design depth is now the one the user gives:
the step, its script and every reader of the table are gone. The upgrade deletes those
rows and drops the table when nothing else is in it; rows of another source stay, with
the table. No other table is touched: a user's rainfall series is never stored.

The way back: the downgrade recreates the table empty, with the constraints and the
indexes of migration 001. The rows come back only from a database backup made before
the upgrade, or from the bootstrap of an older release.

Revision ID: 009
Revises: 008
Create Date: 2026-12-24
"""

from alembic import op

revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Delete the PMAXTP rows, and the table when no other row is left."""
    op.execute("""
        DO $$
        BEGIN
            IF to_regclass('precipitation_data') IS NOT NULL THEN
                DELETE FROM precipitation_data WHERE source = 'IMGW_PMAXTP';
                IF NOT EXISTS (SELECT 1 FROM precipitation_data) THEN
                    DROP TABLE precipitation_data;
                END IF;
            END IF;
        END
        $$
    """)


def downgrade() -> None:
    """Recreate the empty table as migration 001 made it, unless it is still there."""
    op.execute("""
        CREATE TABLE IF NOT EXISTS precipitation_data (
            id SERIAL PRIMARY KEY,
            geom geometry(Point, 2180) NOT NULL,
            duration VARCHAR(10) NOT NULL,
            probability DOUBLE PRECISION NOT NULL,
            precipitation_mm DOUBLE PRECISION NOT NULL,
            source VARCHAR(50) NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT positive_precipitation CHECK (precipitation_mm >= 0),
            CONSTRAINT valid_duration CHECK (duration IN (
                '5min','10min','15min','30min','45min',
                '1h','1.5h','2h','3h','6h','12h','18h','24h','36h','48h','72h'
            )),
            CONSTRAINT valid_probability CHECK (probability IN (
                0.01,0.02,0.03,0.05,0.1,0.2,0.3,0.5,1,2,3,5,10,
                20,30,40,50,60,70,80,90,95,98,98.5,99,99.5,99.9
            )),
            CONSTRAINT unique_precipitation_scenario UNIQUE (geom, duration, probability)
        )
    """)
    for name, columns in (
        ("geom", "USING gist (geom)"),
        ("duration", "(duration)"),
        ("probability", "(probability)"),
        ("scenario", "(duration, probability)"),
    ):
        op.execute(
            f"CREATE INDEX IF NOT EXISTS idx_precipitation_{name} "
            f"ON precipitation_data {columns}"
        )
