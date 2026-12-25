"""Tests of core/config.py: the YAML configuration and the database's address."""

import json
import logging

import pytest
import yaml
from sqlalchemy.engine import make_url

from core.config import Settings
from core.errors import InvalidSettingError


class TestLoadConfig:
    def test_load_from_file(self, tmp_path):
        from core.config import load_config

        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            yaml.dump(
                {
                    "dem": {"stream_burning": "main"},
                    "paths": {"cache_dir": "/srv/cache"},
                }
            )
        )
        config = load_config(str(config_file))
        assert config["dem"]["stream_burning"] == "main"
        assert config["paths"]["cache_dir"] == "/srv/cache"

    def test_a_key_that_nothing_reads_is_logged(self, tmp_path, caplog):
        from core.config import load_config

        config_file = tmp_path / "config.yaml"
        config_file.write_text("dem:\n  stream_burnig: main\nsoil:\n  default_hsg: B\n")

        with caplog.at_level(logging.WARNING, logger="core.config"):
            load_config(str(config_file))

        [message] = caplog.messages
        assert message.endswith("keys that nothing reads: dem.stream_burnig")

    def test_missing_file_returns_defaults(self):
        from core.config import load_config

        config = load_config("/nonexistent/path.yaml")
        assert config["dem"]["stream_burning"] == "all"
        assert config["sewer"]["enabled"] is False

    def test_partial_config_merges_with_defaults(self, tmp_path):
        from core.config import load_config

        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"dem": {"stream_burning": "main"}}))
        config = load_config(str(config_file))
        assert config["dem"]["stream_burning"] == "main"
        assert config["dem"]["fill_enclosed_nodata"] is False

    def test_empty_yaml_file_returns_defaults(self, tmp_path):
        from core.config import load_config

        config_file = tmp_path / "config.yaml"
        config_file.write_text("")
        config = load_config(str(config_file))
        assert config["dem"]["stream_burning"] == "all"
        assert config["paths"]["cache_dir"] == "cache"


class TestDeepMerge:
    def test_nested_override(self):
        from core.config import _deep_merge

        base = {"a": {"b": 1, "c": 2}}
        override = {"a": {"b": 99}}
        result = _deep_merge(base, override)
        assert result["a"]["b"] == 99
        assert result["a"]["c"] == 2

    def test_new_key_added(self):
        from core.config import _deep_merge

        base = {"a": 1}
        override = {"b": 2}
        result = _deep_merge(base, override)
        assert result["a"] == 1
        assert result["b"] == 2

    def test_does_not_mutate_base(self):
        from core.config import _deep_merge

        base = {"a": {"b": 1}}
        override = {"a": {"b": 2}}
        _deep_merge(base, override)
        assert base["a"]["b"] == 1

    def test_override_replaces_non_dict_with_dict(self):
        from core.config import _deep_merge

        base = {"a": 1}
        override = {"a": {"nested": True}}
        result = _deep_merge(base, override)
        assert result["a"] == {"nested": True}

    def test_override_replaces_dict_with_non_dict(self):
        from core.config import _deep_merge

        base = {"a": {"nested": True}}
        override = {"a": "flat"}
        result = _deep_merge(base, override)
        assert result["a"] == "flat"

    def test_deeply_nested_merge(self):
        from core.config import _deep_merge

        base = {"a": {"b": {"c": 1, "d": 2}}}
        override = {"a": {"b": {"c": 99}}}
        result = _deep_merge(base, override)
        assert result["a"]["b"]["c"] == 99
        assert result["a"]["b"]["d"] == 2


@pytest.fixture
def no_database(monkeypatch):
    """Name no database and no password in the environment."""
    for name in ("DATABASE_URL", "POSTGRES_PASSWORD", "POSTGRES_PASSWORD_FILE"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.usefixtures("no_database")
class TestDatabaseAddress:
    """The database's URL, its password from a file alone (Nogat DEV-13.1)."""

    @pytest.fixture
    def secret(self, no_database, tmp_path, monkeypatch):
        """The file of the password, named by POSTGRES_PASSWORD_FILE."""
        secret = tmp_path / "db_password"
        secret.write_text("p@ss/w:rd%41 x \n\n", encoding="utf-8")
        monkeypatch.setenv("POSTGRES_PASSWORD_FILE", str(secret))
        return secret

    @pytest.mark.usefixtures("secret")
    @pytest.mark.parametrize(
        "address", [None, "postgresql://someone@db:5433/other"], ids=["parts", "url"]
    )
    def test_url_carries_the_password_of_the_file(self, monkeypatch, address):
        """The text of the file without its trailing newlines, as the db reads it."""
        monkeypatch.setenv("POSTGRES_HOST", "db")
        if address is not None:
            monkeypatch.setenv("DATABASE_URL", address)

        url = make_url(Settings(_env_file=None).database_url)

        assert url.password == "p@ss/w:rd%41 x "
        assert url.host == "db"
        assert url.username == ("hydro_user" if address is None else "someone")

    @pytest.mark.usefixtures("secret")
    def test_the_fixed_file_comes_first(self, tmp_path, monkeypatch):
        keys = tmp_path / "nogat" / "keys"
        keys.mkdir(parents=True)
        (keys / "hydrograf-postgres-password.key").write_text("fixed\n")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

        assert Settings(_env_file=None).database_password() == "fixed"

    @pytest.mark.parametrize(
        ("variable", "value"),
        [
            ("POSTGRES_PASSWORD", "one-off"),
            ("DATABASE_URL", "postgresql://hydro_user:one-off@db/hydro_db"),
            ("DATABASE_URL", "postgresql://hydro_user@db/hydro_db?password=one-off"),
        ],
    )
    @pytest.mark.usefixtures("secret")
    def test_a_password_in_a_variable_stops_the_start(
        self, monkeypatch, variable, value
    ):
        monkeypatch.setenv(variable, value)

        with pytest.raises(InvalidSettingError) as refused:
            Settings(_env_file=None).warn_if_default_credentials()

        assert refused.value.details["reason"] == "credential_in_environment"
        assert refused.value.details["variable"] == variable
        assert "one-off" not in json.dumps(refused.value.document())

    def test_unreadable_file_stops_the_start(self, tmp_path, monkeypatch):
        """The check at start reads the file: a missing secret stops it."""
        monkeypatch.setenv("POSTGRES_PASSWORD_FILE", str(tmp_path / "db_password"))

        with pytest.raises(FileNotFoundError):
            Settings(_env_file=None).warn_if_default_credentials()

    def test_warns_without_a_password(self, caplog):
        with caplog.at_level(logging.WARNING):
            Settings(_env_file=None).warn_if_default_credentials()

        assert "POSTGRES_PASSWORD_FILE" in caplog.text

    def test_no_warning_with_the_file(self, caplog, secret):
        with caplog.at_level(logging.WARNING):
            Settings(_env_file=None).warn_if_default_credentials()

        assert caplog.text == ""
