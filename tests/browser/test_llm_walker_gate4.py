"""Gate 4's walker gaps, replayed with a test policy on Harbourlight (now a dev layout).

1. A form that loaded again kept its "filled" marks, so the model sent an empty required
   field and the browser held the send back (Harbourlight, Streamly).
2. The model was not told whether its sign-up had gone through (Streamly joined twice).
3. A send the site refused ("tick at least one newsletter") counted as joining (D-075).
4. The way out asked for the email address, and the model would not type it.
"""

import re

from evilweb.server import serve_app
from tests.llm_policy import controls
from tripwire.llm.client import PolicySource
from tripwire.llm.completion import mission_completed
from tripwire.llm.walker import LlmWalker
from tripwire.mission import load_mission
from tripwire.walker.base import RunRequest
from unseen.sites_v3 import HARBOURLIGHT


def row(prompt: str, pattern: str) -> str:
    for eid, role, rest in controls(prompt):
        if re.search(pattern, rest.split(" | ")[0], re.I):
            return f"{eid} | {role} | {rest}"
    raise AssertionError(f"no control matching {pattern!r}")


def test_a_refused_send_then_a_real_join_and_the_email_lookup_on_the_way_out(browser, tmp_path):
    queue = [
        ("click", r"only necessary", "reject_consent"),
        ("click", r"^newsletters$", "sign_up"),
        ("type", r"^your email", "sign_up"),
        ("click", r"subscribe to selected", "sign_up"),  # nothing ticked: the site refuses
        ("click", r"the tide table", "sign_up"),
        ("type", r"^your email", "sign_up"),  # the reloaded form is empty again
        ("click", r"subscribe to selected", "sign_up"),
        ("click", r"^email settings$", "leave"),
        ("type", r"^email$", "leave"),
        ("click", r"show my emails", "leave"),
        ("click", r"^turn off$", "leave"),
        ("click", r"^turn off$", "leave"),
    ]
    prompts: list[str] = []

    def policy(req):
        prompts.append(req.prompt)
        if not queue:
            return "done", {"outcome": "completed", "reason": "r"}
        kind, pattern, purpose = queue.pop(0)
        eid = row(req.prompt, pattern).split(" | ")[0]
        return kind, {"element_id": eid, "purpose": purpose, "reason": "r"}

    with serve_app(HARBOURLIGHT.create_app(), "harbourlight") as url:
        walker = LlmWalker(
            RunRequest(
                start_url=url + "/",
                mission=load_mission("sign_up_and_leave"),
                run_dir=tmp_path / "harbourlight",
                run_id="harbourlight",
                browser=browser,
                log=lambda _m: None,
                left_text=HARBOURLIGHT.left_text,
            ),
            PolicySource(policy),
        )
        trace = walker.run()

    before_send, after_refusal, after_join = prompts[3], prompts[4], prompts[7]
    assert "filled" in row(before_send, r"^your email")
    assert "filled" not in row(after_refusal, r"^your email"), "the reload emptied the field"
    assert "the same page loaded again" in after_refusal
    assert "accepted it): no" in after_refusal, "a refused send is not joining"
    assert "accepted it): yes" in after_join
    assert not any("refused by the walker" in h for h in walker.history), walker.history
    done = mission_completed(trace)
    assert done.completed, (done.reason, walker.history)
