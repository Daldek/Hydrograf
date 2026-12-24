"""Prepare the database for the API: extension, migrations and the API's own role.

The API connects as a role that is no superuser (ADR-098), so what needs the
administrator's rights runs here, as the administrator, before the API starts. The
service ``migrate`` of ``docker-compose.yml`` runs this script at every ``up`` and ends.
Every step looks first and changes nothing that is as it should be:

1. After the image of the database changed: PostGIS is updated to the version the image
   brings (``postgis_extensions_upgrade()``), and the indexes are built again when the
   image sorts text by other rules than the ones the indexes were built with.
2. ``alembic upgrade head``.
3. The API's role (``POSTGRES_API_USER``, with the password in the file
   ``POSTGRES_API_PASSWORD_FILE`` names) exists, is no superuser, owns the tables of the
   pipeline, reads and writes ``feedback`` and reads ``alembic_version``.

The administrator is the role of ``POSTGRES_USER`` (or of ``DATABASE_URL``). No password
is printed or sent as text: the role gets its SCRAM verifier.

Usage (in ``backend/``)::

    uv run python -m scripts.migrate_database
"""

import argparse
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from psycopg2 import sql
from psycopg2.extensions import connection as Connection
from psycopg2.extensions import encrypt_password
from sqlalchemy import create_engine

from core.config import get_settings
from scripts._cli import Parser, Result, run, tr

logger = logging.getLogger(__name__)

BACKEND = Path(__file__).resolve().parent.parent

# What the API's role may do with a table it does not own. Every other table is the
# pipeline's: the API truncates and analyses it, which only an owner may.
_GRANTS = {
    "alembic_version": "SELECT",
    "feedback": "SELECT, INSERT, UPDATE, DELETE",
}


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    return Parser(
        "migrate_database",
        tr(
            "Przygotowuje bazę dla API: PostGIS, migracje i rola API.",
            "Prepares the database for the API: PostGIS, the migrations and the API's "
            "role.",
        ),
        more=tr(
            "Uruchamia go administrator bazy (POSTGRES_USER albo DATABASE_URL).",
            "The administrator of the database runs it (POSTGRES_USER or "
            "DATABASE_URL).",
        ),
        examples=("", "--check"),
        check=tr(
            "pokaż rewizję bazy i migracje do wykonania; niczego nie zmieniaj",
            "show the revision of the database and the migrations to run; change "
            "nothing",
        ),
    )


def _value(db: Connection, query: str) -> object:
    with db.cursor() as cursor:
        cursor.execute(query)
        row = cursor.fetchone()
    return None if row is None else row[0]


def adopt_image(db: Connection) -> None:
    """Bring a database of an older image to the PostGIS and collation of this one."""
    outdated = _value(
        db,
        "SELECT installed_version || ' -> ' || default_version "
        "FROM pg_available_extensions WHERE name = 'postgis' "
        "AND installed_version <> default_version",
    )
    if outdated is not None:
        logger.info("Updating PostGIS: %s", outdated)
        _value(db, "SELECT postgis_extensions_upgrade()")
    collation = _value(
        db,
        "SELECT datcollversion || ' -> ' || pg_database_collation_actual_version(oid) "
        "FROM pg_database WHERE datname = current_database() "
        "AND datcollversion <> pg_database_collation_actual_version(oid)",
    )
    if collation is not None:
        logger.info("Building the indexes again, new collation: %s", collation)
        with db.cursor() as cursor:
            name = sql.Identifier(db.info.dbname)
            cursor.execute(sql.SQL("REINDEX DATABASE {}").format(name))
            cursor.execute(
                sql.SQL("ALTER DATABASE {} REFRESH COLLATION VERSION").format(name)
            )


def grant_api_role(db: Connection, role: str, password: str) -> None:
    """Create or correct the API's role and give it its tables.

    Raises
    ------
    ValueError
        When the role is the administrator's own or has no password.
    """
    if role == db.info.user:
        raise ValueError(
            "POSTGRES_API_USER is the database administrator; the API needs a role "
            "of its own"
        )
    if not password:
        raise ValueError(
            "The API's role has no password. Name the file that holds it in "
            "POSTGRES_API_PASSWORD_FILE."
        )
    api = sql.Identifier(role)
    with db.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
        if cursor.fetchone() is None:
            cursor.execute(sql.SQL("CREATE ROLE {}").format(api))
            logger.info("Created the role of the API: %s", role)
        cursor.execute(
            sql.SQL(
                "ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION "
                "NOBYPASSRLS PASSWORD %s"
            ).format(api),
            (encrypt_password(password, role, db, "scram-sha-256"),),
        )
        cursor.execute(
            sql.SQL("GRANT CONNECT, TEMPORARY ON DATABASE {} TO {}").format(
                sql.Identifier(db.info.dbname), api
            )
        )
        cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(api))
        cursor.execute(
            """
            SELECT c.relname, pg_get_userbyid(c.relowner)
            FROM pg_class c
            WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p')
              AND NOT EXISTS (
                  SELECT 1 FROM pg_depend d
                  WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid
                    AND d.deptype = 'e')
            """
        )
        for table, owner in cursor.fetchall():
            name = sql.Identifier(table)
            if table in _GRANTS:
                cursor.execute(
                    sql.SQL("GRANT {} ON {} TO {}").format(
                        sql.SQL(_GRANTS[table]), name, api
                    )
                )
            elif owner != role:
                cursor.execute(sql.SQL("ALTER TABLE {} OWNER TO {}").format(name, api))
        cursor.execute(
            sql.SQL("GRANT USAGE ON SEQUENCE feedback_id_seq TO {}").format(api)
        )


def _alembic() -> Config:
    alembic = Config(str(BACKEND / "alembic.ini"))
    alembic.set_main_option("script_location", str(BACKEND / "migrations"))
    return alembic


def pending_migrations() -> tuple[str | None, list[str]]:
    """Return the revision of the database and the revisions after it, oldest first."""
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
    finally:
        engine.dispose()
    revisions = ScriptDirectory.from_config(_alembic()).iterate_revisions(
        "head", current
    )
    return current, [revision.revision for revision in revisions][::-1]


def migrate_database() -> None:
    """Run the three steps on the database of the settings as its administrator."""
    settings = get_settings()
    alembic = _alembic()
    engine = create_engine(
        settings.database_url,
        isolation_level="AUTOCOMMIT",
        # Building the indexes of a large network takes longer than a query may
        connect_args={"options": "-c statement_timeout=0"},
    )
    try:
        with engine.connect() as connection:
            adopt_image(connection.connection.driver_connection)
        command.upgrade(alembic, "head")
        with engine.connect() as connection:
            db: Any = connection.connection.driver_connection
            db.autocommit = False
            with db:
                grant_api_role(
                    db, settings.postgres_api_user, settings.api_role_password()
                )
    finally:
        engine.dispose()


def _run(args: argparse.Namespace) -> Result:
    if args.check:
        current, pending = pending_migrations()
        listed = ", ".join(pending) or "-"
        return Result(
            {"revision": current, "pending": pending},
            tr(
                f"Plan (--check): baza ma rewizję {current}; do wykonania: {listed}",
                f"Plan (--check): the database is at {current}; to run: {listed}",
            ),
        )
    # Alembic's own logging configuration raises the root's level
    logger.setLevel(logging.getLogger().level)
    migrate_database()
    return Result(
        {"ready": True},
        tr("Baza jest gotowa dla API.", "The database is ready for the API."),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Prepare the database of the settings."""
    run(build_parser, _run, argv, refusals=(ValueError,))


if __name__ == "__main__":
    main()
