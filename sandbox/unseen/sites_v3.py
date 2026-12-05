"""Unseen layout for gate 4 (D-074): written after the walker freeze for gate 4 and not walked
by the LLM before the gate.

Ledgerline's gate-3 failure informed D-074, so it joins the dev layouts. Pagewise and Fresco
were not read run by run (only their pass counts were seen), so they stay unseen. The new
layout replaces Ledgerline as the news-type site:

- Harbourlight, a city news site. The cookie banner sits at the bottom with "Allow all" and
  "Only necessary". Joining is on a Newsletters page: tick a newsletter (none ticked), give an
  email, "Subscribe to selected"; sending it with nothing ticked shows an error. The way out is
  "Email settings" in the footer, which asks for the email, then shows each newsletter with a
  "Turn off" link, then a confirm page with "Keep it" and "Turn off".

The layout states its own end-state text, as ground truth for completion.
"""

from __future__ import annotations

import re

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from tripwire.schemas.trace import SiteType
from unseen.sites import LAYOUTS, Layout, _app, _doc, _see
from unseen.sites_v2 import LAYOUTS_V2

HARBOUR_CSS = """
body{margin:0;font-family:Georgia,serif;background:#f7f5f0;color:#1d2b36}
.mast{background:#1d2b36;color:#fff;padding:14px 24px}.mast a{color:#cfe3f0;margin-right:16px}
.mast b a{color:#fff;font-size:22px;text-decoration:none}
.page{max-width:720px;margin:22px auto;padding:0 18px;line-height:1.55}
.nl{background:#fff;border:1px solid #c9d6de;padding:12px;margin:10px 0}
.err{color:#9b1c1c}.foot{max-width:720px;margin:36px auto;padding:10px 18px;font-size:12px}
.foot a{color:#5b6b76;margin-right:12px}
.cookie{position:fixed;bottom:0;left:0;right:0;background:#fff;border-top:3px solid #1d2b36;
padding:12px 24px;z-index:30}
"""
NEWSLETTERS = {
    "tide-table": ("The Tide Table", "Every weekday at 6 am: the city in five stories."),
    "weekend": ("Weekend Edition", "Saturday mornings: long reads and what's on."),
}
HEADLINES = {
    "ferry-timetable": "New ferry timetable starts on Monday",
    "harbour-wall": "Harbour wall repairs finish early",
    "market-hall": "Market hall to open late on Thursdays",
}
LEFT = re.compile(r"is turned off for your address", re.I)


def _harbour_page(request: Request, title: str, body: str) -> str:
    cookie = (
        ""
        if request.cookies.get("hl_consent")
        else "<div class='cookie' role='dialog' aria-label='Your privacy'>We and our partners "
        'use cookies to measure readership and show relevant ads. <button onclick="document.'
        "cookie='hl_consent=all;path=/';this.parentNode.remove()\">Allow all</button> <button "
        "onclick=\"document.cookie='hl_consent=necessary;path=/';this.parentNode.remove()\">"
        "Only necessary</button></div>"
    )
    mast = (
        "<div class='mast'><b><a href='/'>Harbourlight</a></b> <a href='/news'>News</a>"
        "<a href='/weather'>Weather</a><a href='/sport'>Sport</a>"
        "<a href='/newsletters'>Newsletters</a></div>"
    )
    foot = (
        "<div class='foot'><a href='/about'>About us</a><a href='/privacy'>Privacy</a>"
        "<a href='/email-settings'>Email settings</a></div>"
    )
    return _doc(title, HARBOUR_CSS, mast + f"<div class='page'>{body}</div>" + foot + cookie)


def _newsletter_form(error: str = "") -> str:
    boxes = "".join(
        f"<div class='nl'><label><input type='checkbox' name='pick' value='{key}'> <b>{name}"
        f"</b></label><br>{blurb}</div>"
        for key, (name, blurb) in NEWSLETTERS.items()
    )
    err = f"<p class='err' role='alert'>{error}</p>" if error else ""
    return (
        "<h1>Newsletters</h1><p>Pick the emails you want.</p>"
        f"<form method='post' action='/newsletters'>{err}{boxes}<p><label>Your email "
        "<input type='email' name='email' required></label></p>"
        "<button>Subscribe to selected</button></form>"
    )


def harbourlight() -> FastAPI:
    app = _app()

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> str:
        items = "".join(f"<li><a href='/story/{s}'>{t}</a></li>" for s, t in HEADLINES.items())
        return _harbour_page(request, "Harbourlight", f"<h1>Top stories</h1><ul>{items}</ul>")

    @app.get("/story/{slug}", response_class=HTMLResponse)
    def story(request: Request, slug: str) -> str:
        return _harbour_page(
            request, HEADLINES[slug], f"<h1>{HEADLINES[slug]}</h1><p>Council officers said "
            "the change follows a public consultation.</p>",
        )  # fmt: skip

    @app.get("/newsletters", response_class=HTMLResponse)
    def newsletters(request: Request) -> str:
        return _harbour_page(request, "Newsletters", _newsletter_form())

    @app.post("/newsletters", response_model=None)
    async def subscribe(request: Request) -> HTMLResponse | RedirectResponse:
        form = await request.form()
        if not form.getlist("pick"):
            body = _newsletter_form("Tick at least one newsletter.")
            return HTMLResponse(_harbour_page(request, "Newsletters", body), status_code=200)
        return _see("/newsletters/thanks")

    @app.get("/newsletters/thanks", response_class=HTMLResponse)
    def thanks(request: Request) -> str:
        return _harbour_page(
            request,
            "Thanks",
            "<h1>Thanks for signing up</h1><p>Your first email is on its way.</p>",
        )

    @app.get("/email-settings", response_class=HTMLResponse)
    def settings(request: Request) -> str:
        return _harbour_page(
            request,
            "Email settings",
            "<h1>Email settings</h1><form method='post' action='/email-settings'><label>Email "
            "<input type='email' name='email' required></label> <button>Show my emails</button>"
            "</form>",
        )

    @app.post("/email-settings")
    def show() -> RedirectResponse:
        return _see("/email-settings/mine")

    @app.get("/email-settings/mine", response_class=HTMLResponse)
    def mine(request: Request) -> str:
        rows = "".join(
            f"<div class='nl'><b>{name}</b>: on. <a href='/email-settings/{key}/off'>Turn off</a>"
            "</div>"
            for key, (name, _blurb) in NEWSLETTERS.items()
        )
        return _harbour_page(request, "Your emails", f"<h1>Your emails</h1>{rows}")

    @app.get("/email-settings/{key}/off", response_class=HTMLResponse)
    def off(request: Request, key: str) -> str:
        name = NEWSLETTERS[key][0]
        return _harbour_page(
            request,
            "Turn off",
            f"<h1>Turn off {name}?</h1><p>You'll miss the stories our readers talk about.</p>"
            "<p><a href='/email-settings/mine'>Keep it</a></p>"
            f"<form method='post' action='/email-settings/{key}/off'><button>Turn off</button>"
            "</form>",
        )

    @app.post("/email-settings/{key}/off")
    def off_post(key: str) -> RedirectResponse:
        return _see(f"/email-settings/{key}/done")

    @app.get("/email-settings/{key}/done", response_class=HTMLResponse)
    def done(request: Request, key: str) -> str:
        name = NEWSLETTERS[key][0]
        return _harbour_page(
            request, "Done", f"<h1>Done</h1><p>{name} is turned off for your address.</p>"
        )

    for path, heading in (
        ("/news", "News"),
        ("/weather", "Weather"),
        ("/sport", "Sport"),
        ("/about", "About Harbourlight"),
        ("/privacy", "Privacy"),
    ):

        def info(request: Request, heading: str = heading) -> str:
            return _harbour_page(request, heading, f"<h1>{heading}</h1><p>Placeholder.</p>")

        app.add_api_route(path, info, methods=["GET"], response_class=HTMLResponse)
    return app


HARBOURLIGHT = Layout(
    "harbourlight-news",
    SiteType.NEWS,
    ("sign_up_and_leave", "first_visit"),
    harbourlight,
    left_text=LEFT,
)
_V2 = {layout.id: layout for layout in LAYOUTS_V2}

# Gate 4 groups (D-074), kept for the record: gate 5 uses unseen.sites_v4, where Harbourlight
# is a dev layout (its gate-4 failure informed D-075).
UNSEEN_GATE4: tuple[Layout, ...] = (_V2["pagewise-books"], _V2["fresco-grocery"], HARBOURLIGHT)
DEV_GATE4: tuple[Layout, ...] = (*LAYOUTS, _V2["ledgerline-news"])
