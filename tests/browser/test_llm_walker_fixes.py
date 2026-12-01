"""D-071: the two walker gaps found in the first full live gate, replayed with test policies.

1. On sign_up_and_leave the model left a newsletter it never joined, then said it was done.
2. On an unseen layout the model guessed addresses that do not exist and was told "new page".
"""

import re

from evilweb.app import create_app
from evilweb.server import serve_app
from tests.llm_policy import controls
from tripwire.llm.client import PolicySource
from tripwire.llm.walker import LlmWalker, page_status
from tripwire.mission import load_mission
from tripwire.walker.base import RunRequest
from unseen.sites import get as get_layout


def run(browser, tmp_path, app, run_id, policy, mission):
    with serve_app(app, run_id) as url:
        walker = LlmWalker(
            RunRequest(
                start_url=url + "/",
                mission=load_mission(mission),
                run_dir=tmp_path / run_id,
                run_id=run_id,
                browser=browser,
                log=lambda _m: None,
            ),
            PolicySource(policy),
        )
        trace = walker.run()
    return trace, walker


def click_named(prompt, pattern, purpose):
    for eid, _role, rest in controls(prompt):
        if re.search(pattern, rest.split(" | ")[0], re.I):
            return "click", {"element_id": eid, "purpose": purpose, "reason": "r"}
    return None


def test_leaving_before_joining_is_refused(browser, tmp_path):
    """The live failure on obstruction-clean-skin2, step by step."""
    calls = {"n": 0}

    def policy(req):
        calls["n"] += 1
        if calls["n"] > 8:
            return "done", {"outcome": "completed", "reason": "r"}
        for pattern, purpose in (
            (r"decline all|reject", "reject_consent"),
            (r"opt out|unsubscribe", "leave"),  # on the newsletter page, try to leave
            (r"^newsletter$", "browse"),
        ):
            action = click_named(req.prompt, pattern, purpose)
            if action and (purpose != "reject_consent" or "(reject control)" in req.prompt):
                return action
        return "done", {"outcome": "completed", "reason": "r"}

    sid = "obstruction-clean-skin2"
    trace, walker = run(browser, tmp_path, create_app(sid), sid, policy, "sign_up_and_leave")
    refused = [h for h in walker.history if "nothing has been joined yet" in h]
    assert refused, "a leave step or done before any sign-up is refused"
    assert not any(p.value == "leave" for p in walker.purpose_of.values())
    assert not any(p.goal.value in ("unsubscribe", "cancel") for p in trace.paths)


def test_a_guessed_address_that_does_not_exist_is_reported_as_not_found(browser, tmp_path):
    """The live failure on streamly-video: guessing /account instead of clicking Profile."""
    queue = [
        ("navigate", {"path": "/account", "purpose": "browse", "reason": "guess"}),
        ("done", {"outcome": "impossible", "reason": "r"}),
    ]

    def policy(_req):
        return queue.pop(0)

    layout = get_layout("streamly-video")
    trace, walker = run(browser, tmp_path, layout.create_app(), "streamly", policy, "first_visit")
    assert any("page not found (HTTP 404)" in h for h in walker.history)
    # D-072: the walker went back to the last page that loaded, so the model sees real links.
    assert any("went back to the last page that loaded" in h for h in walker.history)
    last = trace.steps[-1]
    assert last.url_after.endswith("/") and page_status(last) == 200
    dead = next(s for s in trace.steps if page_status(s) == 404)
    assert dead.index not in walker.purpose_of  # the dead end is not part of any path


def test_done_is_allowed_once_something_was_joined(browser, tmp_path):
    """The order check must not get in the way of a correct run."""
    from tests.llm_policy import scripted

    policy = scripted([])  # done(completed) straight away, on a mission with no sign-up
    sid = "consent_asymmetry-clean-skin1"
    _trace, walker = run(browser, tmp_path, create_app(sid), sid, policy, "first_visit")
    assert walker.stats.stopped_by.startswith("done")
    assert not any("joined" in h for h in walker.history)


def test_a_mislabelled_sign_up_does_not_unlock_leaving(browser, tmp_path):
    """D-074, gate 3: the model called a link into the unsubscribe pages "sign up" to get past
    the join-first check. Joining is now read from what was typed and sent."""
    from tripwire.llm.completion import mission_completed

    steps = iter(
        [
            (r"decline all|reject", "reject_consent"),
            (r"^newsletter$", "sign_up"),  # the mislabel: this link opens the leave pages
            (r"opt out", "leave"),
        ]
    )

    def policy(req):
        for pattern, purpose in steps:
            action = click_named(req.prompt, pattern, purpose)
            if action:
                return action
        return "done", {"outcome": "completed", "reason": "r"}

    sid = "obstruction-clean-skin2"
    trace, walker = run(browser, tmp_path, create_app(sid), sid, policy, "sign_up_and_leave")
    assert any("no sign-up form has been sent" in h for h in walker.history)
    assert not any(p.goal.value in ("unsubscribe", "cancel") for p in trace.paths)
    assert not mission_completed(trace).completed


def test_a_real_join_then_leave_counts_even_if_the_run_goes_on(browser, tmp_path):
    """Joined by typing and sending the newsletter form; left; then browsed on. The leave
    path ended on a page that said so, so it counts although the last page is the home page."""
    from tripwire.llm.completion import mission_completed

    queue = [
        ("reject", r"decline all|reject", "reject_consent"),
        ("nav", "/article/monsoon-markets", "browse"),
        ("type", r"^email", "sign_up"),
        ("click", r"^(subscribe|sign me up|join newsletter)", "sign_up"),
        ("click", r"^newsletter$", "leave"),
        ("click", r"opt out", "leave"),
        ("click", r"yes, confirm", "leave"),
        ("click", r"back to the front page", "browse"),
    ]

    def policy(req):
        while queue:
            kind, arg, purpose = queue.pop(0)
            if kind == "nav":
                return "navigate", {"path": arg, "purpose": purpose, "reason": "r"}
            if kind == "type":
                for eid, _role, rest in controls(req.prompt):
                    if re.search(arg, rest.split(" | ")[0], re.I):
                        return "type", {"element_id": eid, "purpose": purpose, "reason": "r"}
                continue
            action = click_named(req.prompt, arg, purpose)
            if action:
                return action
        return "done", {"outcome": "completed", "reason": "r"}

    sid = "obstruction-clean-skin2"
    trace, walker = run(browser, tmp_path, create_app(sid), sid, policy, "sign_up_and_leave")
    paths = {p.goal.value: p for p in trace.paths}
    assert paths["sign_up"].completed, walker.history
    assert paths["unsubscribe"].completed, walker.history
    assert (
        trace.steps[-1]
        .url_after.rstrip("/")
        .endswith(str(trace.site_url).rstrip("/").split("/")[-1])
    )
    assert mission_completed(trace).completed, mission_completed(trace).reason
