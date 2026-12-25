"""Where the loaded data come from, and moments with their zone (DAT-3.1, DAT-7.1).

``data_origins`` has a row for each file a loaded set was made from: its provider, the
key of its dataset, its version in the store, its SHA-256, when it was loaded and by
which run (``core.data_origins``). Of the rows loaded before this revision nobody kept
that: a set that has any gets one row that names nothing, so an unknown origin is seen
as unknown. Nothing is loaded again.

The columns ``updated_at`` of revision 001 were TIMESTAMP without a zone; they become
TIMESTAMPTZ, their values read as UTC. With the session in UTC PostgreSQL only changes
the type and rewrites no row.

The downgrade drops the table, and with it the origins recorded since; it gives the
columns their former type, in UTC. No other row changes either way.

Revision ID: 010
Revises: 009
Create Date: 2026-12-24
"""

from alembic import op

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None

# The tables that hold a loaded set; the first tells whether it has rows
SETS = {
    "streams": "stream_network",
    "bdot_streams": "bdot_streams",
    "land_cover": "land_cover",
    "soil_hsg": "soil_hsg",
    "depressions": "depressions",
    "sewers": "sewer_nodes",
}
# precipitation_data is there only where revision 009 found rows of another source
MOMENTS = ("precipitation_data", "sewer_nodes", "sewer_network")


def _set_type(name: str) -> None:
    op.execute("SET LOCAL TIME ZONE 'UTC'")
    for table in MOMENTS:
        op.execute(f"ALTER TABLE IF EXISTS {table} ALTER COLUMN updated_at TYPE {name}")


def upgrade() -> None:
    """Create the table, name the unknown origins and give the moments their zone."""
    names = ", ".join(f"'{name}'" for name in SETS)
    op.execute(f"""
        CREATE TABLE data_origins (
            id SERIAL PRIMARY KEY,
            loaded_set VARCHAR(32) NOT NULL,
            provider TEXT,
            dataset TEXT,
            version TEXT,
            area_code TEXT,
            sha256 CHAR(64),
            loaded_at TIMESTAMPTZ,
            run_id TEXT,
            CONSTRAINT chk_data_origins_set CHECK (loaded_set IN ({names})),
            CONSTRAINT chk_data_origins_sha256 CHECK (sha256 ~ '^[0-9a-f]{{64}}$'),
            CONSTRAINT chk_data_origins_known CHECK (
                (loaded_at IS NOT NULL AND run_id IS NOT NULL AND sha256 IS NOT NULL)
                OR num_nonnulls(provider, dataset, version, area_code, sha256,
                                loaded_at, run_id) = 0
            )
        )
    """)
    op.execute("CREATE INDEX idx_data_origins_set ON data_origins (loaded_set)")
    op.execute(
        "COMMENT ON TABLE data_origins IS 'The files each loaded set was made from; a "
        "row that names nothing: loaded before revision 010, origin unknown.'"
    )
    for name, table in SETS.items():
        op.execute(
            f"INSERT INTO data_origins (loaded_set) SELECT '{name}' "
            f"WHERE EXISTS (SELECT 1 FROM {table})"
        )
    _set_type("TIMESTAMPTZ")


def downgrade() -> None:
    """Give the moments their former type and drop the table."""
    _set_type("TIMESTAMP")
    op.execute("DROP TABLE data_origins")
