"""The role the API connects as, against PostGIS (ADR-098).

``scripts.migrate_database`` prepares a private database as a deployment's; the tests
connect as the role it sets up.
"""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from tests.conftest_db import _get_db_url, prepare_database, requires_db
from tests.scratch_db import scratch_database

pytestmark = [pytest.mark.db, requires_db]


@pytest.fixture(scope="module")
def database_url():
    with scratch_database() as url:
        yield url


@pytest.fixture
def api(database_url):
    """A connection of the API's role."""
    engine = create_engine(database_url)
    with engine.connect() as connection:
        yield connection
    engine.dispose()


def owners(connection) -> dict[str, str]:
    rows = connection.execute(
        text("SELECT tablename, tableowner FROM pg_tables WHERE schemaname = 'public'")
    )
    return {row.tablename: row.tableowner for row in rows}


def test_the_role_has_no_rights_beyond_its_database(api):
    role = api.execute(
        text(
            "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, "
            "rolbypassrls FROM pg_roles WHERE rolname = current_user"
        )
    ).one()

    assert not any(role)


@pytest.mark.parametrize(
    "statement",
    [
        "COPY (SELECT 1) TO PROGRAM 'true'",
        "COPY (SELECT 1) TO '/tmp/hydrograf-role-test'",
        "SELECT pg_read_file('/etc/passwd')",
        "CREATE TABLE of_the_api (id integer)",
        "CREATE EXTENSION postgis_raster",
        "ALTER TABLE feedback ADD COLUMN note text",
        "UPDATE alembic_version SET version_num = '001'",
    ],
)
def test_the_role_is_refused_what_only_the_administrator_may(api, statement):
    with pytest.raises(ProgrammingError) as refused:
        api.execute(text(statement))

    assert refused.value.orig.pgcode == "42501"


def test_the_role_owns_the_tables_of_the_pipeline_alone(api):
    tables = owners(api)
    of_the_administrator = {
        name for name, owner in tables.items() if owner != api.engine.url.username
    }

    assert of_the_administrator == {"alembic_version", "feedback", "spatial_ref_sys"}


def test_the_role_can_do_the_work_of_the_pipeline_and_of_the_reports(api):
    api.execute(text("TRUNCATE TABLE sewer_network RESTART IDENTITY CASCADE"))
    api.execute(text("ANALYZE stream_network"))
    api.execute(text("CREATE TEMP TABLE staged (id integer)"))
    report = api.execute(
        text("INSERT INTO feedback (message) VALUES ('a report') RETURNING id")
    ).scalar_one()
    api.execute(
        text("UPDATE feedback SET is_read = true WHERE id = :id"), {"id": report}
    )
    api.execute(text("DELETE FROM feedback WHERE id = :id"), {"id": report})
    assert api.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def test_a_table_the_administrator_adds_is_the_roles_after_the_next_run(database_url):
    """A second run changes nothing but what a migration has added since."""
    admin_url = (
        create_engine(_get_db_url())
        .url.set(database=create_engine(database_url).url.database)
        .render_as_string(hide_password=False)
    )
    admin = create_engine(admin_url)
    with admin.begin() as connection:
        connection.execute(text("CREATE TABLE added_later (id serial)"))

    prepare_database(admin_url)

    with admin.connect() as connection:
        assert owners(connection)["added_later"] == "hydro_api"
    admin.dispose()
