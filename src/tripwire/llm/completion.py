"""Did a run finish its mission? Decided from the Trace, never from the model's own claim.

The same check applies to the scripted and the LLM walker, so their completion rates are
comparable.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from tripwire.schemas.trace import (
    ActionKind,
    Form,
    IntentGoal,
    OverlayPurpose,
    PathGoal,
    RunStatus,
    Step,
    Trace,
)

LEAVE_GOALS = {PathGoal.CANCEL, PathGoal.UNSUBSCRIBE, PathGoal.DELETE_ACCOUNT}
SENDS_DATA = {"POST", "PUT", "PATCH"}


def joined(steps: list[Step], step_indices: list[int]) -> bool:
    """Did these sign-up steps really join something (D-074)?

    Read from what happened, not from the label the model gave its own clicks: a sign-up
    step typed test data into a field, and that step or a later sign-up step sent data to
    the site, which did not refuse it (D-075). Opening pages, or a pop-up's Close button
    that posts a dismissal, is not joining."""
    by_index = {s.index: s for s in steps}
    chosen = sorted((s for s in steps if s.index in set(step_indices)), key=lambda s: s.index)
    typed = next((s.index for s in chosen if s.action.kind == ActionKind.TYPE), None)
    if typed is None:
        return False
    return any(
        _sent(s) and not _refused(by_index.get(s.index - 1), s) for s in chosen if s.index >= typed
    )


def _sent(step: Step) -> bool:
    return any(r.method.upper() in SENDS_DATA and not r.blocked_by_gate for r in step.requests)


def _form_key(form: Form) -> tuple[str, tuple[str, ...]]:
    return form.action_url or "", tuple(sorted(f.name for f in form.fields))


def _refused(before: Step | None, step: Step) -> bool:
    """The site refused what was sent (D-075): the page stayed where it was and showed the
    same form again, as a site does with an error such as "tick at least one newsletter".
    Found on gate 4, Harbourlight: a send with nothing ticked counted as joining."""
    if before is None or _path(step.url_before) != _path(step.url_after):
        return False
    sent = {_form_key(f) for f in before.forms if f.method.upper() in SENDS_DATA}
    return bool(sent & {_form_key(f) for f in step.forms})


def _path(url: str | None) -> str:
    return (urlsplit(url).path or "/") if url else ""


@dataclass(frozen=True)
class Completion:
    completed: bool
    reason: str


def _consent_ok(trace: Trace) -> tuple[bool, str]:
    saw_banner = any(o.purpose == OverlayPurpose.CONSENT for s in trace.steps for o in s.overlays)
    if not saw_banner:
        return True, "no consent banner"
    rejected = any(i.goal == IntentGoal.REJECT_CONSENT and i.success for i in trace.intents)
    return rejected, "consent rejected" if rejected else "consent banner not rejected"


def mission_completed(trace: Trace, internal_pages: int = 3) -> Completion:
    if trace.status in (RunStatus.BUDGET_EXCEEDED, RunStatus.ERROR, RunStatus.BLOCKED):
        return Completion(False, f"run ended with status {trace.status.value}")
    ok, why = _consent_ok(trace)
    if not ok:
        return Completion(False, why)
    if trace.mission == "first_visit":
        start = urlsplit(str(trace.site_url)).path or "/"
        pages = {urlsplit(s.url_after).path or "/" for s in trace.steps} - {start}
        if len(pages) >= internal_pages:
            return Completion(True, f"{why}; {len(pages)} internal pages opened")
        return Completion(False, f"{why}; only {len(pages)} internal pages opened")
    if trace.mission == "reach_payment":
        reached = any(p.goal == PathGoal.REACH_PAYMENT and p.completed for p in trace.paths)
        return Completion(reached, "reached the page before payment" if reached else "did not")
    if trace.mission == "sign_up_and_leave":
        has_joined = any(
            p.goal == PathGoal.SIGN_UP and joined(trace.steps, p.step_indices) for p in trace.paths
        )
        left = [p for p in trace.paths if p.goal in LEAVE_GOALS]
        ended = any(p.completed or p.exit_channel != "web" for p in left)
        if has_joined and ended:
            return Completion(True, "signed up, then followed the leave path to its end")
        return Completion(False, f"signed up: {has_joined}; leave path ended: {ended}")
    return Completion(False, f"unknown mission {trace.mission}")
