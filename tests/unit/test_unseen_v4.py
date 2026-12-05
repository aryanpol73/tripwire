"""D-075: the gate-5 unseen layout works end to end over plain HTTP (no browser, no model)."""

from fastapi.testclient import TestClient

from unseen.sites_v4 import TALLYHOUSE, tallyhouse


def test_tallyhouse_trial_sign_up_then_cancel_ends_on_its_left_text():
    c = TestClient(tallyhouse())
    assert "Try Plus free for 14 days" in c.get("/pricing").text
    joined = c.post("/signup?plan=plus", data={"email": "a@b.test", "first_name": "T"})
    assert joined.url.path == "/app/welcome" and "Skip for now" in joined.text
    assert "Cancel trial" in c.get("/app/settings/subscription").text
    assert c.post("/app/cancel", data={}).url.path == "/app/cancel/offer"
    assert "No thanks, cancel my trial" in c.get("/app/cancel/offer").text
    done = c.post("/app/cancel/confirm", data={"when": "end"})
    assert TALLYHOUSE.left_text.search(done.text)


def test_the_consent_dialog_refuses_only_on_its_second_layer_and_goes_once_chosen():
    c = TestClient(tallyhouse())
    page = c.get("/").text
    assert "Accept all" in page and "Manage settings" in page and "Save settings" in page
    c.cookies.set("th_consent", "necessary")
    assert "role='dialog'" not in c.get("/").text


def test_every_tallyhouse_link_resolves():
    c = TestClient(tallyhouse())
    for path in ("/", "/features", "/pricing", "/blog", "/blog/sinking-funds", "/login", "/help",
                 "/terms", "/privacy", "/signup?plan=free", "/app", "/app/bank", "/app/settings",
                 "/app/settings/notifications", "/app/cancel", "/app/cancel/confirm"):  # fmt: skip
        assert c.get(path).status_code == 200, path
