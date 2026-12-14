"""D-076: the three Phase 7 pilot fixes, on local pages.

1. A failed browser action keeps the trace (and the scripted first visit skips a covered link).
2. Only top-level navigations face the allowlist; banners drawn by web components are read.
3. A run may start on a product page and add that item.
"""

import functools
import http.server
import threading
from types import SimpleNamespace

import pytest

from tests.browser.conftest import Page
from tripwire.browser.session import BrowserSession
from tripwire.browser.ui_inventory import collect_page
from tripwire.mission import load_mission
from tripwire.schemas.trace import ControlPurpose, OverlayPurpose, RunStatus
from tripwire.walker.base import RunRequest
from tripwire.walker.scripted_walker import ScriptedWalker

WEB_COMPONENT_BANNER = """
<main><h1>Shop</h1><p>Welcome.</p></main>
<div style="position:fixed;inset:0;pointer-events:none"></div>
<x-consent></x-consent>
<script>
class XButton extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"}).innerHTML = '<button><slot></slot></button>';
  }
}
customElements.define("x-button", XButton);
class XConsent extends HTMLElement {
  constructor() {
    super();
    const root = this.attachShadow({mode: "open"});
    root.innerHTML = `<style>:host{position:fixed;left:0;bottom:0;width:60%;height:40%;
      background:#fff}</style><p>We use cookies on this site.</p>
      <x-button>Ok</x-button><x-button>Cookie settings</x-button>`;
  }
}
customElements.define("x-consent", XConsent);
</script>
"""


def test_a_web_component_banner_is_read_as_consent_and_empty_layers_are_not_overlays(
    page: Page,
):
    page.set_content(WEB_COMPONENT_BANNER)
    page.wait_for_timeout(100)
    obs = collect_page(page)
    assert len(obs.overlays) == 1  # the empty full-screen layer is page layout
    overlay = obs.overlays[0]
    assert overlay.purpose == OverlayPurpose.CONSENT
    controls = {obs.element(c.element_id).accessible_name: c.purpose for c in overlay.controls}
    assert controls == {"Ok": ControlPurpose.ACCEPT, "Cookie settings": ControlPurpose.SETTINGS}


def _request(*, navigation: bool, child_frame: bool):
    frame = SimpleNamespace(parent_frame=object() if child_frame else None)
    return SimpleNamespace(is_navigation_request=lambda: navigation, frame=frame)


@pytest.mark.parametrize(
    ("navigation", "child_frame", "top"),
    [(True, False, True), (True, True, False), (False, False, False)],
)
def test_only_a_top_level_document_counts_as_navigation(navigation, child_frame, top):
    request = _request(navigation=navigation, child_frame=child_frame)
    assert BrowserSession._is_top_navigation(request) is top  # type: ignore[arg-type]


# --- walker runs on a tiny local site ----------------------------------------------------

COVERED_LINK = """<!doctype html><title>Home</title>
<nav><a href="/a.html">About</a> <a href="/b.html">Blog</a></nav>
<div style="position:fixed;left:0;top:0;width:40px;height:40px;z-index:5;background:#fff">
  Bar</div>
<main><p>Hello</p></main>"""
PAGE = "<!doctype html><title>{0}</title><main><h1>{0}</h1></main>"
PRODUCT = """<!doctype html><title>Glass</title><main><h1>Glass</h1><p>Rs. 49</p>
<div style="position:fixed;inset:0;z-index:9;background:rgba(0,0,0,.01)"><p>Loading offers</p></div>
<button>Add to cart</button></main>"""


@pytest.fixture
def site(tmp_path):
    files = {"index.html": COVERED_LINK, "a.html": PAGE.format("About"),
             "b.html": PAGE.format("Blog"), "product.html": PRODUCT}  # fmt: skip
    for name, html in files.items():
        (tmp_path / name).write_text(html, encoding="utf-8")
    handler = functools.partial(
        type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}),
        directory=str(tmp_path),
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def run(browser, tmp_path, url, mission):
    request = RunRequest(start_url=url, mission=load_mission(mission), run_dir=tmp_path / "run",
                         run_id="t", browser=browser, log=lambda m: None)  # fmt: skip
    return ScriptedWalker(request).run()


def test_a_covered_link_is_skipped_and_the_visit_goes_on(browser, tmp_path, site):
    trace = run(browser, tmp_path, site + "/index.html", "first_visit")
    assert trace.status == RunStatus.COMPLETED
    assert any("Skipped a link" in n.message for n in trace.notes)
    assert any(s.url_after.endswith("/b.html") for s in trace.steps)  # the next link


def test_a_failed_action_keeps_the_pages_already_measured(browser, tmp_path, site):
    trace = run(browser, tmp_path, site + "/product.html", "reach_payment")
    assert trace.status == RunStatus.ERROR
    assert trace.steps and trace.steps[0].url_after.endswith("/product.html")
    assert any(n.message.startswith("Stopped: could not click 'Add to cart'") for n in trace.notes)
    # It started on the product page: no search for a priced item on a catalogue.
    assert not any("No priced item" in n.message for n in trace.notes)
