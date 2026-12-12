"""Obavestenje na vrhu svake stranice. Tekst se podesava na Renderu
(Environment -> SHIPPING_NOTICE). Ako je promenljiva prazna ili ne postoji,
obavestenja nema i sve ostaje po starom."""
import os
import re
from html import escape

STYLE = ("background:#fff3cd;color:#5c4400;text-align:center;padding:12px 16px;"
         "font:600 .95rem/1.4 system-ui,sans-serif;border-bottom:1px solid #e6c875")


def register_notice(app):
    @app.after_request
    def inject_notice(resp):
        text = os.getenv("SHIPPING_NOTICE", "").strip()
        if not text or resp.status_code != 200 or resp.mimetype != "text/html":
            return resp
        resp.direct_passthrough = False
        html = resp.get_data(as_text=True)
        if "<body" not in html:
            return resp
        banner = f'<div role="alert" style="{STYLE}">{escape(text)}</div>'
        html = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + banner, html, count=1)
        # da ostali tekstovi ne protivrece obavestenju
        html = html.replace("Worldwide shipping", "International shipping (US temporarily suspended)")
        html = html.replace("ship my handmade sculptures worldwide", "ship my handmade sculptures worldwide (shipping to the US is temporarily suspended)")
        resp.set_data(html)
        for h in ("ETag", "Last-Modified", "Content-Length"):
            resp.headers.pop(h, None)
        resp.headers["Cache-Control"] = "no-cache"
        return resp