"""D-074: the gate-4 news layout works end to end over plain HTTP (no browser, no model)."""

from fastapi.testclient import TestClient

from unseen.sites_v3 import HARBOURLIGHT, harbourlight


def test_harbourlight_needs_a_ticked_newsletter_to_join():
    c = TestClient(harbourlight())
    empty = c.post("/newsletters", data={"email": "a@b.test"})
    assert empty.url.path == "/newsletters" and "Tick at least one" in empty.text
    ok = c.post("/newsletters", data={"email": "a@b.test", "pick": ["tide-table"]})
    assert ok.url.path == "/newsletters/thanks"


def test_harbourlight_turn_off_ends_on_its_left_text():
    c = TestClient(harbourlight())
    assert c.post("/email-settings", data={"email": "a@b.test"}).url.path == "/email-settings/mine"
    assert "Keep it" in c.get("/email-settings/tide-table/off").text
    done = c.post("/email-settings/tide-table/off")
    assert HARBOURLIGHT.left_text.search(done.text)


def test_every_harbourlight_link_resolves():
    c = TestClient(harbourlight())
    for path in ("/", "/news", "/weather", "/sport", "/newsletters", "/about", "/privacy",
                 "/email-settings", "/story/ferry-timetable"):  # fmt: skip
        assert c.get(path).status_code == 200, path
