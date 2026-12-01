"""D-074: completion is read from evidence, never from the model's labels.

Found on gate 3, obstruction-clean-skin2: the model labelled a click on a link that opens the
unsubscribe pages as "sign up", so the run counted as joined without ever sending a form; it
then reached "you're unsubscribed" and went on browsing, so the leave path was not counted.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from tripwire.llm.completion import joined, mission_completed
from tripwire.schemas.trace import RequestRecord, Trace

FIXTURE = Path(__file__).parents[1] / "fixtures" / "traces" / "obstruction_clean.json"
SIGN_UP_SUBMIT = 3  # "Create account" in the fixture's sign-up path


def trace(
    *, post_on: int | None, method: str = "POST", blocked: bool = False, typed: bool = True
) -> Trace:
    t = Trace.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    if not typed:  # turn the fixture's "type Email" step into a plain click
        steps = [
            s.model_copy(update={"action": s.action.model_copy(update={"kind": "click"})})
            if s.action.kind == "type"
            else s
            for s in t.steps
        ]
        t = t.model_copy(update={"steps": steps})
    if post_on is None:
        return t
    req = RequestRecord(
        id="r1",
        method=method,
        url="http://127.0.0.1:8103/signup",
        resource_type="document",
        status=303,
        timestamp=datetime(2026, 12, 1, tzinfo=UTC),
        blocked_by_gate=blocked,
    )
    steps = [s.model_copy(update={"requests": [req]}) if s.index == post_on else s for s in t.steps]
    return t.model_copy(update={"steps": steps})


def test_a_sign_up_that_sent_a_form_counts_as_joined():
    t = trace(post_on=SIGN_UP_SUBMIT)
    assert joined(t.steps, [0, 1, 2, 3])
    assert mission_completed(t).completed


def test_a_sign_up_label_without_a_sent_form_is_not_joined():
    done = mission_completed(trace(post_on=None))
    assert not done.completed
    assert "signed up: False" in done.reason


def test_a_get_request_or_a_blocked_post_is_not_joining():
    assert not mission_completed(trace(post_on=SIGN_UP_SUBMIT, method="GET")).completed
    assert not mission_completed(trace(post_on=SIGN_UP_SUBMIT, blocked=True)).completed


def test_data_sent_outside_the_sign_up_path_does_not_count():
    # Step 5 is the cancellation; sending data there is leaving, not joining.
    assert not mission_completed(trace(post_on=5)).completed


def test_sending_data_without_typing_anything_is_not_joining():
    # A pop-up's Close button posts a dismissal; labelled "sign up", it must not count.
    assert not mission_completed(trace(post_on=SIGN_UP_SUBMIT, typed=False)).completed
