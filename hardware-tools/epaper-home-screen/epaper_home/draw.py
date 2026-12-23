"""A 1-bit canvas that remembers every box it draws, so a test can prove that nothing overlaps."""
import math
import os
from collections import namedtuple
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

W, H = 800, 480
MARGIN = 24
BLACK, WHITE = 0, 1

FONTS = {                           # name: (weight, size)
    "big": ("Bold", 42), "title": ("Bold", 31), "head": ("SemiBold", 27),
    "strong": ("SemiBold", 22), "number": ("Bold", 22), "body": ("Medium", 20), "small": ("Medium", 18),
    "tiny": ("Medium", 15), "label": ("Bold", 16),
}

# kind: "text", "mark" (a bar or a picture), "panel" (a box around text), "rule" (a separating line), "lost" (a text that
# found no room at all, so nothing was drawn)
Box = namedtuple("Box", "kind label x0 y0 x1 y1")


@lru_cache(maxsize=None)
def font(name):
    weight, size = FONTS[name]
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "Inter-%s.ttf" % weight)
    # The basic layout engine: Pillow uses Raqm only where it finds the library, and the two space letters differently.
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)


class Canvas:
    def __init__(self):
        self.image = Image.new("1", (W, H), WHITE)
        self.d = ImageDraw.Draw(self.image)
        self.d.fontmode = "1"                               # no gray edges: the panel has none
        self.boxes = []

    def note(self, kind, label, box):
        self.boxes.append(Box(kind, label, *box))

    # ---------- text ----------
    def width(self, s, name):
        return self.d.textlength(s, font=font(name))

    def text(self, x, y, s, name, ink=BLACK, anchor="la"):
        """Draws `s` and returns its width."""
        if not s:
            return 0
        self.d.text((x, y), s, font=font(name), fill=ink, anchor=anchor)
        self.note("text", s, self.d.textbbox((x, y), s, font=font(name), anchor=anchor))
        return self.width(s, name)

    def fit(self, s, width, names):
        """(text, font): the first font in which `s` is no wider than `width`; if none is, the last one, end cut off."""
        for name in names:
            if self.width(s, name) <= width:
                return s, name
        cut = s
        while cut and self.width(cut + "...", names[-1]) > width:
            cut = cut[:-1]
        if not cut:
            self.note("lost", s, (0, 0, 0, 0))              # nothing on the picture shows this, so the test must hear of it
        return cut.rstrip() + "..." if cut else "", names[-1]

    def fitted(self, x, y, s, width, names, ink=BLACK, anchor="la"):
        return self.text(x, y, *self.fit(s, width, names), ink=ink, anchor=anchor)

    # ---------- areas ----------
    def panel(self, x0, y0, x1, y1, label="panel", ink=BLACK):
        self.d.rectangle((x0, y0, x1, y1), fill=ink)
        self.note("panel", label, (x0, y0, x1, y1))

    def rule(self, x0, y0, x1, y1, width=1):
        self.d.line((x0, y0, x1, y1), fill=BLACK, width=width)
        self.note("rule", "line", (x0, y0, x1, y1))

    def tag(self, x, y, s, name, solid, height=30):
        """A word in a box: solid = it is happening now or needs a person. Returns the right edge."""
        right = x + self.width(s, name) + 18
        self.d.rectangle((x, y, right, y + height), fill=BLACK if solid else WHITE, outline=BLACK, width=2)
        self.note("panel", s, (x, y, right, y + height))
        self.text(x + 9, y + height / 2, s, name, WHITE if solid else BLACK, "lm")
        return right

    # ---------- marks ----------
    def bar(self, x0, y0, x1, y1, share, limit=None):
        """A level from 0 to 1 in a frame. `limit` draws a line across the bar at that share."""
        self.d.rectangle((x0, y0, x1, y1), outline=BLACK, width=2)
        share = min(max(share, 0.0), 1.0)
        if share > 0:
            self.d.rectangle((x0, y0, x0 + max(4, (x1 - x0) * share), y1), fill=BLACK)
        top, bottom = y0, y1
        if limit is not None:
            x, top, bottom = x0 + (x1 - x0) * limit, y0 - 5, y1 + 5
            if share >= limit:
                self.d.line((x, y0, x, y1), fill=WHITE, width=2)
            self.d.line((x, top, x, y0), fill=BLACK, width=2)
            self.d.line((x, y1, x, bottom), fill=BLACK, width=2)
        self.note("mark", "bar", (x0, top, x1, bottom))

    def battery(self, x, y, value, ink=BLACK):
        """A battery-shaped level, 39 x 14. The shape keeps it apart from the other bars on a page."""
        share = {"OK": 1.0, "Low": 0.1}.get(value, value / 100.0 if isinstance(value, float) else 0.0)
        self.d.rectangle((x, y, x + 35, y + 13), outline=ink, width=2)
        self.d.rectangle((x + 36, y + 4, x + 38, y + 9), fill=ink)
        if share > 0:
            self.d.rectangle((x + 3, y + 3, x + 3 + max(2, 29 * min(share, 1.0)), y + 10), fill=ink)
        self.note("mark", "battery", (x, y, x + 38, y + 13))

    def padlock(self, x, y, locked, ink=BLACK):
        """23 x 29 (29 wide when open). Locked is solid with a closed shackle, open is an outline."""
        paper = WHITE if ink == BLACK else BLACK
        left = x + (4 if locked else 14)
        self.d.arc((left, y, left + 14, y + 20), 180, 360, fill=ink, width=3)
        self.d.line((left + 1, y + 10, left + 1, y + 14), fill=ink, width=3)
        if locked:
            self.d.line((left + 13, y + 10, left + 13, y + 14), fill=ink, width=3)
        self.d.rectangle((x, y + 13, x + 22, y + 28), fill=ink if locked else paper, outline=ink, width=2)
        self.d.ellipse((x + 9, y + 18, x + 13, y + 22), fill=paper if locked else ink)
        self.note("mark", "padlock", (x, y, x + (22 if locked else 28), y + 28))

    def arrow(self, x, y):
        self.d.polygon([(x, y), (x + 11, y + 9), (x, y + 18)], fill=BLACK)
        self.note("mark", "arrow", (x, y, x + 11, y + 18))

    def hatch(self, x0, y0, x1, y1, step=5):
        """A striped box, the second "colour" of a black-and-white chart."""
        x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
        tall = y1 - y0
        for x in range(x0 - tall, x1, step):
            left, right = max(x, x0), min(x + tall, x1)
            self.d.line((left, y0 + left - x, right, y0 + right - x), fill=BLACK, width=1)
        self.d.rectangle((x0, y0, x1, y1), outline=BLACK, width=1)

    def weather(self, cx, cy, condition, ink=WHITE):
        """About 30 px, from Home Assistant's weather condition words."""
        paper = BLACK if ink == WHITE else WHITE
        kind = WEATHER.get(condition, ("cloud", ""))[0]
        if kind == "sun":
            self._sun(cx, cy, 7, ink)
        elif kind == "moon":
            self._disc(cx - 1, cy, 10, ink)
            self._disc(cx + 5, cy - 4, 9, paper)
        elif kind == "partly":
            self._sun(cx + 6, cy - 5, 5, ink)
            self.d.ellipse((cx - 17, cy - 9, cx + 12, cy + 14), fill=paper)
            self._cloud(cx - 2, cy + 3, ink)
        elif kind == "fog":
            for k in range(4):
                self.d.line((cx - 13 + 3 * (k % 2), cy - 9 + 6 * k, cx + 10 + 3 * (k % 2), cy - 9 + 6 * k), fill=ink, width=2)
        elif kind == "wind":
            for k, long in enumerate((20, 26, 15)):
                self.d.line((cx - 13, cy - 7 + 7 * k, cx - 13 + long, cy - 7 + 7 * k), fill=ink, width=2)
        elif kind == "cloud":
            self._cloud(cx, cy, ink)
        else:
            self._cloud(cx, cy - 5, ink)
            for dx in (-8, 0, 8):
                if kind == "rain":
                    self.d.line((cx + dx + 2, cy + 8, cx + dx - 1, cy + 14), fill=ink, width=2)
                elif kind == "snow":
                    self._disc(cx + dx, cy + 11, 2, ink)
            if kind == "storm":
                self.d.polygon([(cx + 2, cy + 6), (cx - 5, cy + 12), (cx, cy + 12), (cx - 3, cy + 18), (cx + 6, cy + 10),
                                (cx + 1, cy + 10)], fill=ink)
        self.note("mark", "weather", (cx - 17, cy - 15, cx + 17, cy + 18))

    def _disc(self, x, y, r, ink):
        self.d.ellipse((x - r, y - r, x + r, y + r), fill=ink)

    def _sun(self, x, y, r, ink):
        self._disc(x, y, r, ink)
        for k in range(8):
            c, s = math.cos(math.radians(45 * k)), math.sin(math.radians(45 * k))
            self.d.line((x + (r + 3) * c, y + (r + 3) * s, x + (r + 7) * c, y + (r + 7) * s), fill=ink, width=2)

    def _cloud(self, x, y, ink):
        self.d.ellipse((x - 13, y - 2, x - 1, y + 10), fill=ink)
        self.d.ellipse((x - 7, y - 9, x + 7, y + 5), fill=ink)
        self.d.ellipse((x + 1, y - 3, x + 13, y + 9), fill=ink)
        self.d.rectangle((x - 7, y + 2, x + 7, y + 10), fill=ink)


WEATHER = {                         # Home Assistant condition: (picture, words)
    "clear-night": ("moon", "Clear"), "sunny": ("sun", "Sunny"), "partlycloudy": ("partly", "Partly Cloudy"),
    "cloudy": ("cloud", "Cloudy"), "fog": ("fog", "Fog"), "windy": ("wind", "Windy"),
    "windy-variant": ("wind", "Windy"), "rainy": ("rain", "Rain"), "pouring": ("rain", "Heavy Rain"),
    "hail": ("snow", "Hail"), "snowy": ("snow", "Snow"), "snowy-rainy": ("snow", "Sleet"),
    "lightning": ("storm", "Thunderstorm"), "lightning-rainy": ("storm", "Thunderstorm"),
    "exceptional": ("cloud", "Severe Weather"),
}
