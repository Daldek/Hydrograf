"""Drop precipitation_data: Hydrograf holds no precipitation data (ADR-095).

The table held the precipitation quantiles of a grid of points that step 6 of the
bootstrap downloaded, from which the API computed the design depth of a hydrograph
(ADR-069). The design depth is now the one the user gives (ADR-095): the step, its
script and every reader of the table are gone, and the rows go with the table.

The downgrade recreates the table empty, with its constraints and its indexes as
migration 001 created them; the rows are not restored.

Revision ID: 008
Create Date: 2026-12-12
"""

from alembic import op

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Drop the table with its rows, constraints and indexes."""
    op.execute("DROP TABLE IF EXISTS precipitation_data CASCADE")


def downgrade() -> None:
    """Recreate the empty table with its constraints and indexes of migration 001."""
    op.execute("""
        CREATE TABLE precipitation_data (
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
    op.execute(
        "CREATE INDEX idx_precipitation_geom ON precipitation_data USING GIST (geom)"
    )
    op.execute(
        "CREATE INDEX idx_precipitation_duration ON precipitation_data USING btree (duration)"
    )
    op.execute(
        "CREATE INDEX idx_precipitation_probability ON precipitation_data USING btree (probability)"
    )
    op.execute(
        "CREATE INDEX idx_precipitation_scenario ON precipitation_data USING btree (duration, probability)"
    )
