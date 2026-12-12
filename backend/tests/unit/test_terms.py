"""
The regulamin of a deployment (core/terms.py; Nogat DEV-15.7, DEV-18.1; ADR-084).

The kit's template is filled from `[nogat.operator]` and the entry `hydrograf` of the
table `gui`: the blocks of Hydrograf's data sources and of the base maps the page
offers stay, the others go, every value is escaped, and a value missing means no page
at all.
"""

import logging
import re
import shutil

import pytest

from core.basemaps import catalogue
from core.config import KIT_DIR, Settings, nogat_table
from core.terms import DATA_BLOCKS, TEMPLATE, build_terms, fill

# The blocks of a deployment with the default base maps, all of the catalogue
KEPT = (*DATA_BLOCKS, "osm")

OPERATOR = """
[nogat]
gui = { hydrograf = "https://hydrograf.example/", hydrolog = "https://hl.example/" }

[nogat.operator]
name = "Jan Kowalski"
email = "kontakt@example.pl"
terms_effective = 2026-11-20
processor = "Cloudflare, Inc."
processor_transfer = "Dane mogą być przekazywane do USA."
processor_cookie = ""
mail_provider = "Poczta <Example>"
mail_transfer = ""
"""


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    """Return the Settings of a deployment with the given nogat.toml."""
    monkeypatch.delenv("HYDROGRAF_GUI", raising=False)
    monkeypatch.delenv("HYDROGRAF_BASEMAPS", raising=False)
    monkeypatch.delenv("NOGAT_BASEMAPS", raising=False)

    def settings(text: str, hydrograf_gui: str = "") -> Settings:
        path = tmp_path / "nogat.toml"
        path.write_text(text, encoding="utf-8")
        return Settings(nogat_config=str(path), hydrograf_gui=hydrograf_gui)

    nogat_table.cache_clear()
    yield settings
    nogat_table.cache_clear()


class TestFill:
    TEMPLATE = (
        "<h1>{{service_name}}</h1>\n"
        "<!-- block: gugik -->\n<h3>GUGiK</h3>\n<!-- /block -->\n"
        "<!-- block: chmu -->\n<h3>ČHMÚ</h3>\n<!-- /block -->\n"
        "<!-- block: copernicus -->\n<h3>Copernicus</h3>\n<!-- /block -->\n"
        "<p>{{processor_transfer}}</p>\n"
    )

    def test_listed_blocks_stay_without_markers_and_the_others_go(self):
        page = fill(
            self.TEMPLATE,
            {"service_name": "Hydrograf", "processor_transfer": ""},
            ["gugik"],
        )

        assert page == "<h1>Hydrograf</h1>\n<h3>GUGiK</h3>\n<p></p>\n"

    def test_values_are_escaped(self):
        page = fill(
            self.TEMPLATE,
            {"service_name": '<b>"H" & H</b>', "processor_transfer": ""},
            [],
        )

        assert "<h1>&lt;b&gt;&quot;H&quot; &amp; H&lt;/b&gt;</h1>" in page

    @pytest.mark.parametrize(
        "values",
        [{"processor_transfer": ""}, {"service_name": " ", "processor_transfer": ""}],
        ids=["missing", "empty"],
    )
    def test_a_required_value_missing_or_empty_is_refused(self, values):
        with pytest.raises(ValueError, match="service_name"):
            fill(self.TEMPLATE, values, [])


def test_the_kit_template_has_every_block_hydrograf_may_keep():
    """A block renamed in a new kit would drop a data source from the page unseen."""
    template = (KIT_DIR / TEMPLATE).read_text(encoding="utf-8")
    basemap_blocks = {block for entry in catalogue() for block in entry["blocks"]}

    for name in {*DATA_BLOCKS, *basemap_blocks}:
        assert f"<!-- block: {name} -->" in template, name


def _block_headings() -> dict[str, str]:
    """The heading of every block of the kit's template, by the block's name."""
    template = (KIT_DIR / TEMPLATE).read_text(encoding="utf-8")
    return dict(re.findall(r"<!-- block: ([a-z-]+) -->\n<h3>(.+?)</h3>", template))


class TestBuildTerms:
    def test_page_of_the_deployment(self, deployment):
        terms = build_terms(deployment(OPERATOR))

        assert terms is not None
        assert terms.operator_email == "kontakt@example.pl"
        assert terms.version == "1.1"
        page = terms.page
        # Every field is filled: the project's, the operator's and the address
        assert "<h1>Regulamin serwisu Hydrograf</h1>" in page
        assert "Wersja 1.1, obowiązuje od 2026-11-20" in page
        assert "Serwis prowadzi Jan Kowalski" in page
        assert 'href="mailto:kontakt@example.pl"' in page
        assert "Ruch do serwisu przechodzi przez Cloudflare, Inc." in page
        assert "https://hydrograf.example/" in page
        assert "w usłudze Poczta &lt;Example&gt;." in page
        assert "Dane mogą być przekazywane do USA." in page
        assert "na licencji MIT" in page
        assert 'href="https://github.com/Daldek/Hydrograf"' in page
        assert 'href="css/tokens.css"' in page
        assert 'href="nogat/nogat-terms.css"' in page
        assert "{{" not in page
        assert "<!-- block" not in page
        # Only the blocks of Hydrograf's data sources and of its default base maps:
        # no Copernicus (CORINE is not used) and no other provider's
        headings = _block_headings()
        assert set(KEPT) <= set(headings)
        for name, heading in headings.items():
            assert (f"<h3>{heading}</h3>" in page) is (name in KEPT), name
        assert "Copernicus" not in page
        assert "Esri" not in page
        # No rainfall data: the design depth is the user's, not IMGW-PIB's PMAXTP
        # (ADR-095)
        assert "PMAXTP" not in page
        assert "klimat.imgw.pl" not in page
        # GUGiK's block links its conditions of reuse, restating none (ECO-065, ECO-068)
        assert (
            "Warunki ponownego wykorzystywania danych GUGiK: "
            '<a href="https://www.gov.pl/web/gugik/ponowne-wykorzystanie-informacji-'
            'sektora-publicznego">'
        ) in page
        assert "nieodpłatnie" not in page

    def test_no_operator_no_page(self, deployment):
        assert build_terms(deployment('[nogat]\ngui = {hydrograf = "/"}\n')) is None

    def test_no_file_no_page(self):
        assert build_terms(Settings(nogat_config="")) is None

    def test_a_value_missing_means_no_page_and_the_log_names_no_value(
        self, deployment, caplog
    ):
        text = OPERATOR.replace('email = "kontakt@example.pl"\n', "")

        with caplog.at_level(logging.WARNING, logger="core.terms"):
            assert build_terms(deployment(text)) is None

        assert "operator_email" in caplog.text
        assert "Jan Kowalski" not in caplog.text

    def test_without_the_address_of_hydrograf_no_page(self, deployment):
        text = OPERATOR.replace('hydrograf = "https://hydrograf.example/", ', "")

        assert build_terms(deployment(text)) is None

    def test_hydrograf_gui_names_the_address_before_the_file(self, deployment):
        settings = deployment(
            OPERATOR, hydrograf_gui='{"hydrograf": "https://hydroni.example/"}'
        )

        terms = build_terms(settings)

        assert terms is not None
        assert "https://hydroni.example/" in terms.page
        assert "https://hydrograf.example/" not in terms.page

    def test_the_version_is_the_templates(self, deployment, tmp_path):
        kit = shutil.copytree(KIT_DIR, tmp_path / "kit")
        template = (kit / TEMPLATE).read_text(encoding="utf-8")
        (kit / TEMPLATE).write_text(
            template.replace("Wersja 1.1,", "Wersja 2.3,"), encoding="utf-8"
        )

        terms = build_terms(deployment(OPERATOR), kit)

        assert terms is not None
        assert terms.version == "2.3"

    def test_a_template_without_a_version_means_no_page(
        self, deployment, tmp_path, caplog
    ):
        kit = shutil.copytree(KIT_DIR, tmp_path / "kit")
        template = (kit / TEMPLATE).read_text(encoding="utf-8")
        (kit / TEMPLATE).write_text(
            re.sub(r"Wersja \d+\.\d+", "Wersja", template), encoding="utf-8"
        )

        with caplog.at_level(logging.WARNING, logger="core.terms"):
            assert build_terms(deployment(OPERATOR), kit) is None

        assert "names no version" in caplog.text

    @pytest.mark.parametrize(
        ("value", "served"),
        [('"2026-11-20"', True), ('"20.11.2026"', False), ("20261120", False)],
        ids=["text-date", "other-format", "number"],
    )
    def test_terms_effective_is_a_date(self, deployment, value, served):
        text = OPERATOR.replace(
            "terms_effective = 2026-11-20", f"terms_effective = {value}"
        )

        assert (build_terms(deployment(text)) is not None) is served

    @pytest.mark.parametrize(
        ("basemaps", "osm"),
        [("[]", False), ('["gugik-ortho"]', False), ('["openfreemap"]', True)],
        ids=["none", "orthophoto", "openfreemap"],
    )
    def test_the_base_maps_offered_choose_the_osm_block(
        self, deployment, basemaps, osm
    ):
        text = OPERATOR.replace("[nogat]\n", f"[nogat]\nbasemaps = {basemaps}\n", 1)
        headings = _block_headings()

        terms = build_terms(deployment(text))

        assert terms is not None
        assert (f"<h3>{headings['osm']}</h3>" in terms.page) is osm
        assert f"<h3>{headings['gugik']}</h3>" in terms.page
