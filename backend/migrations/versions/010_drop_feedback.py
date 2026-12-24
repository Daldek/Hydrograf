"""Drop the reports: „Zgłoś uwagę” is the front's (ADR-104).

``feedback`` held the reports of users and what they were sent with. The routes that
wrote and read them left with Hydrograf's front end, and the front keeps the reports of
every application. The upgrade refuses while the table holds a row, because it cannot
know whether the front has it: the operator takes the reports over, or decides that they
are not wanted, and deletes them (docs/USAGE.md, "Reports of the former front end").

The way back: the downgrade recreates the table empty, as migrations 002 and 007 left it.

Revision ID: 010
Revises: 009
Create Date: 2026-12-24
"""

from alembic import op

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None

_LEGACY = "Form before ADR-084 only; no new report fills it (Nogat DEV-15.12)."


def upgrade() -> None:
    """Drop the empty table; refuse, changing nothing, while a report is in it."""
    op.execute("""
        DO $$
        DECLARE
            reports BIGINT;
        BEGIN
            LOCK TABLE feedback IN ACCESS EXCLUSIVE MODE;
            SELECT count(*) INTO reports FROM feedback;
            IF reports > 0 THEN
                RAISE EXCEPTION 'The table feedback still holds % report(s).', reports
                    USING HINT = 'Import them in the front, then run DELETE FROM '
                        'feedback and start again; docs/USAGE.md, "Reports of the '
                        'former front end".';
            END IF;
            DROP TABLE feedback;
        END
        $$
    """)


def downgrade() -> None:
    """Recreate the empty table with its index and comments."""
    op.execute("""
        CREATE TABLE feedback (
            id SERIAL PRIMARY KEY,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            message TEXT NOT NULL CHECK (length(message) BETWEEN 1 AND 5000),
            contact TEXT CHECK (length(contact) <= 200),
            page_url TEXT,
            user_agent TEXT,
            diagnostics JSONB,
            is_read BOOLEAN NOT NULL DEFAULT false,
            context JSONB
        )
    """)
    op.execute(
        "CREATE INDEX idx_feedback_created_at ON feedback USING btree (created_at DESC)"
    )
    op.execute(
        "COMMENT ON COLUMN feedback.context IS 'The view, station, parameters and "
        "app version of the report (Nogat DEV-15.12, ADR-084).'"
    )
    for column in ("contact", "page_url", "user_agent", "diagnostics"):
        op.execute(f"COMMENT ON COLUMN feedback.{column} IS '{_LEGACY}'")
