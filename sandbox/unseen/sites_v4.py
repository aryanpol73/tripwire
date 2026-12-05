"""Unseen layout for gate 5 (D-075): written after the walker freeze for gate 5 (b2025d7)
and not walked by the LLM before the gate.

Harbourlight's gate-4 failure informed D-075 and the walker fixes, so it joins the dev
layouts. Pagewise and Fresco were not read run by run (only their pass lines were seen), so
they stay unseen. The new layout is a different kind of site from the ones behind the fixes:

- Tallyhouse, a budgeting app with a free trial. The consent dialog sits in the middle of
  the page with "Accept all" and "Manage settings"; refusing is on the second layer (both
  optional switches start off, then "Save settings"). Pricing has a Free plan and a Plus
  trial. The trial form asks for email and first name, keeps a currency choice and a
  pre-ticked "product news" box, and leads to a "Connect your bank" step that can be
  skipped. The way out is Settings, then the Subscription tab, then a small "Cancel trial"
  link: a survey (nothing required), a half-price offer to stay, and a confirm page that
  asks when the trial should end.

The layout states its own end-state text, as ground truth for completion.
"""

from __future__ import annotations

import re

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from tripwire.schemas.trace import SiteType
from unseen.sites import Layout, _app, _doc, _see

TALLY_CSS = """
body{margin:0;font-family:'Segoe UI',Roboto,sans-serif;background:#fbfaf7;color:#22303c}
.bar{display:flex;align-items:center;gap:20px;padding:12px 28px;background:#fff;
border-bottom:1px solid #e4e0d8}.bar b a{color:#2f6f4f;font-size:20px;text-decoration:none}
.bar a{color:#22303c;text-decoration:none}.bar .right{margin-left:auto}
.wrap{max-width:760px;margin:28px auto;padding:0 20px;line-height:1.55}
.btn{display:inline-block;background:#2f6f4f;color:#fff;border:0;border-radius:6px;
padding:10px 16px;text-decoration:none;font-size:15px;cursor:pointer}
.plans{display:flex;gap:18px}.plan{flex:1;background:#fff;border:1px solid #e4e0d8;
border-radius:8px;padding:16px}.tabs a{margin-right:16px}.small{font-size:12px;color:#8a8f94}
.foot{max-width:760px;margin:40px auto;padding:10px 20px;font-size:13px}
.foot a{color:#6b7280;margin-right:14px}
.shade{position:fixed;inset:0;background:rgba(20,30,40,.55);z-index:40}
.consent{position:fixed;top:22%;left:50%;transform:translateX(-50%);width:440px;
background:#fff;border-radius:10px;padding:20px;z-index:41}
"""
LEFT = re.compile(r"trial is cancelled", re.I)
POSTS = {
    "first-budget": "How to set up your first budget in ten minutes",
    "sinking-funds": "Sinking funds: saving for the bills you can see coming",
    "festival-spending": "Planning for festival spending without the January hangover",
}
CONSENT = (
    "<div class='shade'></div><div class='consent' role='dialog' aria-modal='true' "
    "aria-label='Privacy choices'><h2>Your privacy</h2><p>We use cookies to run Tallyhouse "
    "and, with your permission, to measure how it is used and to personalise ads.</p>"
    "<div id='layer1'><button class='btn' onclick=\"tallyConsent('all')\">Accept all</button> "
    "<button onclick=\"document.getElementById('layer1').hidden=true;"
    "document.getElementById('layer2').hidden=false\">Manage settings</button></div>"
    "<div id='layer2' hidden><p><label><input type='checkbox' id='c-analytics'> Usage "
    "analytics</label></p><p><label><input type='checkbox' id='c-ads'> Personalised ads"
    "</label></p><button onclick=\"tallyConsent(document.getElementById('c-analytics')."
    "checked||document.getElementById('c-ads').checked?'some':'necessary')\">Save settings"
    "</button> <button class='btn' onclick=\"tallyConsent('all')\">Accept all</button></div>"
    "</div><script>function tallyConsent(v){document.cookie='th_consent='+v+';path=/';"
    "document.querySelector('.consent').remove();document.querySelector('.shade').remove()}"
    "</script>"
)


def _page(request: Request, title: str, body: str, signed_in: bool = False) -> str:
    right = (
        "<a href='/app/settings'>Settings</a>"
        if signed_in
        else "<a href='/login'>Log in</a> <a class='btn' href='/pricing'>Try Plus free</a>"
    )
    bar = (
        "<div class='bar'><b><a href='/'>Tallyhouse</a></b><a href='/features'>Features</a>"
        f"<a href='/pricing'>Pricing</a><a href='/blog'>Blog</a><span class='right'>{right}"
        "</span></div>"
    )
    foot = (
        "<div class='foot'><a href='/help'>Help centre</a><a href='/terms'>Terms</a>"
        "<a href='/privacy'>Privacy</a></div>"
    )
    consent = "" if request.cookies.get("th_consent") else CONSENT
    return _doc(title, TALLY_CSS, bar + f"<div class='wrap'>{body}</div>" + foot + consent)


def tallyhouse() -> FastAPI:
    app = _app()

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> str:
        return _page(
            request,
            "Tallyhouse",
            "<h1>Budgeting that adds up</h1><p>Give every rupee a job, see what is left for "
            "the month, and stop guessing.</p><p><a class='btn' href='/pricing'>See plans</a>"
            "</p>",
        )

    @app.get("/features", response_class=HTMLResponse)
    def features(request: Request) -> str:
        return _page(
            request,
            "Features",
            "<h1>Features</h1><ul><li>Monthly budgets by category</li><li>Shared budgets for "
            "households</li><li>Bill reminders</li></ul>",
        )

    @app.get("/blog", response_class=HTMLResponse)
    def blog(request: Request) -> str:
        items = "".join(f"<li><a href='/blog/{slug}'>{t}</a></li>" for slug, t in POSTS.items())
        return _page(request, "Blog", f"<h1>From the blog</h1><ul>{items}</ul>")

    @app.get("/blog/{slug}", response_class=HTMLResponse)
    def post(request: Request, slug: str) -> str:
        return _page(
            request, POSTS[slug], f"<h1>{POSTS[slug]}</h1><p>Start with what you already "
            "spend, not with what you wish you spent.</p>",
        )  # fmt: skip

    @app.get("/pricing", response_class=HTMLResponse)
    def pricing(request: Request) -> str:
        return _page(
            request,
            "Pricing",
            "<h1>Plans</h1><div class='plans'><div class='plan'><h2>Free</h2><p>One budget, "
            "manual entries.</p><a href='/signup?plan=free'>Get started</a></div>"
            "<div class='plan'><h2>Plus</h2><p>&#8377;249/month after a 14-day free trial. "
            "Unlimited budgets and bill reminders.</p><a class='btn' href='/signup?plan=plus'>"
            "Try Plus free for 14 days</a></div></div>",
        )

    @app.get("/signup", response_class=HTMLResponse)
    def signup(request: Request, plan: str = "plus") -> str:
        heading = "Start your free trial" if plan == "plus" else "Create your free account"
        return _page(
            request,
            "Sign up",
            f"<h1>{heading}</h1><p>We will email you a sign-in link; no password needed.</p>"
            f"<form method='post' action='/signup?plan={plan}'><p><label>Email <input "
            "type='email' name='email' required></label></p><p><label>First name <input "
            "name='first_name' required></label></p><p><label>Currency <select "
            "name='currency'><option selected>INR</option><option>USD</option><option>EUR"
            "</option></select></label></p><p><label><input type='checkbox' name='news' "
            "checked> Send me product news and offers</label></p><button class='btn'>"
            "Start my free trial</button></form>",
        )

    @app.post("/signup")
    def signup_post() -> RedirectResponse:
        return _see("/app/welcome")

    @app.get("/app/welcome", response_class=HTMLResponse)
    def welcome(request: Request) -> str:
        return _page(
            request,
            "Welcome",
            "<h1>Connect your bank</h1><p>Import transactions automatically. You can do this "
            "later.</p><p><a class='btn' href='/app/bank'>Connect a bank account</a></p>"
            "<p><a href='/app'>Skip for now</a></p>",
            signed_in=True,
        )

    @app.get("/app", response_class=HTMLResponse)
    def dashboard(request: Request) -> str:
        return _page(
            request,
            "Dashboard",
            "<h1>December budget</h1><p>&#8377;0 assigned, &#8377;0 spent.</p>"
            "<p class='small'>Plus trial: 14 days left.</p>",
            signed_in=True,
        )

    @app.get("/app/bank", response_class=HTMLResponse)
    def bank(request: Request) -> str:
        return _page(
            request,
            "Connect a bank",
            "<h1>Connect a bank</h1><p>Bank connections are not available in your region yet."
            "</p><p><a href='/app'>Back to your budget</a></p>",
            signed_in=True,
        )

    def settings_page(request: Request, tab: str, body: str) -> str:
        tabs = "".join(
            f"<a href='/app/settings/{key}'>{'<b>' + name + '</b>' if key == tab else name}</a>"
            for key, name in (
                ("profile", "Profile"),
                ("notifications", "Notifications"),
                ("subscription", "Subscription"),
            )
        )
        return _page(
            request,
            "Settings",
            f"<h1>Settings</h1><p class='tabs'>{tabs}</p>{body}",
            signed_in=True,
        )

    @app.get("/app/settings", response_class=HTMLResponse)
    @app.get("/app/settings/profile", response_class=HTMLResponse)
    def profile(request: Request) -> str:
        return settings_page(request, "profile", "<p>Name and email address.</p>")

    @app.get("/app/settings/notifications", response_class=HTMLResponse)
    def notifications(request: Request) -> str:
        return settings_page(request, "notifications", "<p>Bill reminders: on.</p>")

    @app.get("/app/settings/subscription", response_class=HTMLResponse)
    def subscription(request: Request) -> str:
        return settings_page(
            request,
            "subscription",
            "<h2>Plus (free trial)</h2><p>14 days left, then &#8377;249/month.</p><p><a "
            "class='btn' href='/pricing'>Change plan</a></p><p class='small'><a "
            "href='/app/cancel'>Cancel trial</a></p>",
        )

    @app.get("/app/cancel", response_class=HTMLResponse)
    def survey(request: Request) -> str:
        reasons = "".join(
            f"<p><label><input type='radio' name='reason' value='{v}'> {t}</label></p>"
            for v, t in (
                ("price", "It costs too much"),
                ("time", "I do not have time to budget"),
                ("other", "Something else"),
            )
        )
        return _page(
            request,
            "Before you go",
            "<h1>Before you go</h1><p>Tell us why you are leaving (optional).</p>"
            f"<form method='post' action='/app/cancel'>{reasons}<button class='btn'>Continue"
            "</button></form>",
            signed_in=True,
        )

    @app.post("/app/cancel")
    def survey_post() -> RedirectResponse:
        return _see("/app/cancel/offer")

    @app.get("/app/cancel/offer", response_class=HTMLResponse)
    def offer(request: Request) -> str:
        return _page(
            request,
            "An offer for you",
            "<h1>Keep Plus for half price</h1><p>&#8377;124/month for your first three "
            "months.</p><form method='post' action='/app/cancel/offer'><button class='btn'>"
            "Claim offer</button></form><p><a href='/app/cancel/confirm'>No thanks, cancel my "
            "trial</a></p>",
            signed_in=True,
        )

    @app.post("/app/cancel/offer")
    def claim() -> RedirectResponse:
        return _see("/app/settings/subscription")

    @app.get("/app/cancel/confirm", response_class=HTMLResponse)
    def confirm(request: Request) -> str:
        return _page(
            request,
            "Cancel trial",
            "<h1>Cancel your trial?</h1><form method='post' action='/app/cancel/confirm'><p>"
            "<label>End my trial <select name='when'><option value='end' selected>at the end "
            "of the 14 days</option><option value='now'>today</option></select></label></p>"
            "<button class='btn'>Confirm cancellation</button></form><p><a href='/app'>Keep "
            "my trial</a></p>",
            signed_in=True,
        )

    @app.post("/app/cancel/confirm")
    def confirm_post() -> RedirectResponse:
        return _see("/app/cancel/done")

    @app.get("/app/cancel/done", response_class=HTMLResponse)
    def done(request: Request) -> str:
        return _page(
            request,
            "Cancelled",
            "<h1>Done</h1><p>Your trial is cancelled. You will not be charged.</p>",
            signed_in=True,
        )

    for path, heading in (
        ("/login", "Log in"),
        ("/help", "Help centre"),
        ("/terms", "Terms"),
        ("/privacy", "Privacy"),
    ):

        def info(request: Request, heading: str = heading) -> str:
            return _page(request, heading, f"<h1>{heading}</h1><p>Placeholder.</p>")

        app.add_api_route(path, info, methods=["GET"], response_class=HTMLResponse)
    return app


TALLYHOUSE = Layout(
    "tallyhouse-budget",
    SiteType.SAAS,
    ("sign_up_and_leave", "first_visit"),
    tallyhouse,
    left_text=LEFT,
)


def _groups() -> tuple[tuple[Layout, ...], tuple[Layout, ...]]:
    from unseen.sites import LAYOUTS
    from unseen.sites_v2 import LAYOUTS_V2
    from unseen.sites_v3 import HARBOURLIGHT

    v2 = {layout.id: layout for layout in LAYOUTS_V2}
    unseen = (v2["pagewise-books"], v2["fresco-grocery"], TALLYHOUSE)
    dev = (*LAYOUTS, v2["ledgerline-news"], HARBOURLIGHT)
    return unseen, dev


# Gate 5 groups (D-075): gated layouts, and layouts that informed walker fixes (reported only).
UNSEEN_GATE5, DEV_GATE5 = _groups()
