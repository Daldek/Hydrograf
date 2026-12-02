"""Browser test of the guide's former anchors (js/guide.js; Nogat DEV-2.6, ADR-093).

Nogat's plan 2026-12-02-english-identifiers, test 4: each former anchor of its
Appendix C opens its part and the address shows the current one. A published link
names the guide's former folder, so each is opened as ``/instrukcja/#<former>``:
nginx answers 308 to ``/guide/`` (``tests/e2e/site.py`` routes it as
``docker/nginx.conf`` does), the browser keeps the fragment, and the page rewrites it
to the current id, without a new entry in the history, and shows that part below its
top bar. A former anchor written into the address of the open guide is rewritten the
same way.
"""

from playwright.sync_api import Page

from tests.contract.test_guide_anchors import guide_aliases
from tests.e2e.browser import Tab

# Where the part of an anchor is on screen: the top of its element, the bottom of
# the guide's sticky top bar and the height of the window [px]
PLACE = """(id) => {
  const part = document.getElementById(id);
  return {
    top: part.getBoundingClientRect().top,
    bar: document.querySelector('.topbar').getBoundingClientRect().bottom,
    height: innerHeight,
  };
}"""


def _shown(page: Page, anchor: str) -> bool:
    """Whether the part ``anchor`` starts in the window, below the top bar."""
    place = page.evaluate(PLACE, anchor)
    return bool(place["bar"] - 1 <= place["top"] < place["height"])


def test_every_former_anchor_opens_its_part_under_the_current_one(tab: Tab) -> None:
    page = tab.page
    base = tab.site.base
    wrong = {}
    for former, anchor in guide_aliases().items():
        page.goto(f"{base}/instrukcja/#{former}", wait_until="load")

        found = (page.url, _shown(page, anchor))
        if found != (f"{base}/guide/#{anchor}", True):
            wrong[former] = found

    assert wrong == {}


def test_the_former_anchor_leaves_no_entry_in_the_history(tab: Tab) -> None:
    page = tab.page
    page.goto(f"{tab.site.base}/guide/", wait_until="load")
    entries = page.evaluate("history.length")

    page.goto(f"{tab.site.base}/instrukcja/#o-ksztalt", wait_until="load")

    assert page.evaluate("history.length") == entries + 1
    page.go_back(wait_until="load")
    assert page.url == f"{tab.site.base}/guide/"


def test_a_former_anchor_written_into_the_address_is_rewritten(tab: Tab) -> None:
    page = tab.page
    page.goto(f"{tab.site.base}/guide/", wait_until="load")
    entries = page.evaluate("history.length")

    page.evaluate("location.hash = 'o-ksztalt'")

    page.wait_for_function("() => location.hash === '#o-shape'")
    # The person's own navigation is the one new entry
    assert page.evaluate("history.length") == entries + 1
    assert _shown(page, "o-shape")
