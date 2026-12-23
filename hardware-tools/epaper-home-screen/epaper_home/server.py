"""A small HTTP server for the panel, and for a look from a browser.

    GET /device/screen.png      the picture for the panel; moves the rotation (?button=next: go to the next page)
    GET /device/sleep           seconds until the panel should wake again
    GET /                       all pages in a browser
    GET /pages/NAME.png         one page; looking changes nothing
    GET /health                 {"data_age_s": ..., "shown": ..., "next_wake_in_s": ...}; null = nothing read or asked yet

It has no login and it shows which doors are unlocked: keep it inside the home network.
"""
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageChops

from . import config, pages, rules
from .rotation import Rotation
from .snapshot import Store


def png(image, invert=False):
    """The bytes of a 1-bit PNG. The panel's image component paints white pixels as black ink, hence `invert`."""
    if invert:                      # through "L": a "1" image may hold white as 1, and 255 - 1 is still white
        image = ImageChops.invert(image.convert("L")).convert("1", dither=Image.Dither.NONE)
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


class App:
    def __init__(self, cfg, client):
        self.cfg = cfg
        self.store = Store(cfg, client)
        self.rotation = Rotation(cfg["rotation"], self.store.path("rotation"))
        self.wanted = [f(cfg) for f in (config.state_entities, config.history_entities, config.climate_entities)]

    def refresh(self):
        return self.store.refresh(*self.wanted)

    def refresh_forever(self):
        while True:
            self.refresh()
            time.sleep(self.cfg["refresh_min"] * 60)

    def look(self, now):
        """(the snapshot, whether a leak sensor is wet); (None, False) when the data cannot be put together at all."""
        try:
            snap = self.store.snapshot(now)
            return snap, bool(rules.leaking(snap, self.cfg))
        except Exception as error:                          # the panel must get a picture and a sleep time all the same
            print("no snapshot: %r" % error, flush=True)
            return None, False

    def draw(self, name, now, snap=None):
        try:
            return pages.draw(name, snap or self.store.snapshot(now), self.cfg).image
        except Exception as error:                          # a picture that says so beats an old picture that does not
            print("page %s failed: %r" % (name, error), flush=True)
            return pages.failed(name, now, self.cfg).image

    def respond(self, path, query):
        """(status, content type, body) of a GET request."""
        now = time.time()
        if path.startswith("/device/"):
            snap, alarm = self.look(now)
            if path == "/device/screen.png":
                name = self.rotation.device_page(now, query.get("button") == ["next"], alarm)
                print("%s panel: %s" % (time.strftime("%H:%M:%S"), name), flush=True)
                return 200, "image/png", png(self.draw(name, now, snap), self.cfg["panel_inverts"])
            if path == "/device/sleep":
                return 200, "text/plain", str(self.rotation.sleep_s(now, alarm)).encode()
        for name in config.PAGE_NAMES:
            if path == "/pages/%s.png" % name:
                return 200, "image/png", png(self.draw(name, now))
        if path == "/":
            return 200, "text/html; charset=utf-8", INDEX.encode()
        if path == "/health":
            read_at, wake_at = self.store.read("states")["t"], self.rotation.state["wake_at"]
            health = {"data_age_s": round(now - read_at) if read_at else None, "shown": self.rotation.state["shown"],
                      "next_wake_in_s": round(wake_at - now) if wake_at else None}
            return 200, "application/json", json.dumps(health).encode()
        return 404, "text/plain", b"not found"


INDEX = """<!doctype html><meta name="viewport" content="width=device-width"><title>Home screen</title>
<body style="margin:12px;background:#ddd;font-family:sans-serif">%s""" % "".join(
    '<p>%s</p><img src="/pages/%s.png" alt="%s page" style="width:100%%;max-width:800px">' % (n.title(), n, n)
    for n in config.PAGE_NAMES)


def handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30                                        # seconds; a connection that says nothing does not stay

        def do_GET(self):
            url = urlparse(self.path)
            status, kind, body = app.respond(url.path, parse_qs(url.query))
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return Handler


def serve(cfg, client):
    app = App(cfg, client)
    threading.Thread(target=app.refresh_forever, daemon=True).start()
    print("pages at http://localhost:%d/" % cfg["port"], flush=True)
    ThreadingHTTPServer((cfg["host"], cfg["port"]), handler(app)).serve_forever()
