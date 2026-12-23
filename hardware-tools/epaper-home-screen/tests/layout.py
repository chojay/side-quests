"""Finds layout faults in the boxes a Canvas remembers. Used by test_layout.py."""
from epaper_home.draw import H, W

GAP = 2                             # pixels that must stay free between a text and a bar, or a box it does not stand in
WORD = 4                            # ... and between two texts side by side: with less they read as one


def _apart(a, b, gap=0, beside=None):
    beside = gap if beside is None else beside
    return a.x1 + beside <= b.x0 or b.x1 + beside <= a.x0 or a.y1 + gap <= b.y0 or b.y1 + gap <= a.y0


def _inside(a, panel):
    return panel.x0 < a.x0 and a.x1 < panel.x1 and panel.y0 < a.y0 and a.y1 < panel.y1


def faults(canvas):
    """Every text or bar that leaves the canvas, meets another one, crosses the edge of a box or a line, or got no room."""
    out = []
    items = [b for b in canvas.boxes if b.kind in ("text", "mark")]
    for a in canvas.boxes:
        if a.x0 < 0 or a.y0 < 0 or a.x1 > W or a.y1 > H:
            out.append(("off canvas", a.label))
        if a.kind == "lost":
            out.append(("lost", a.label))
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if not (_apart(a, b, GAP) if "mark" in (a.kind, b.kind) else _apart(a, b, 0, WORD)):
                out.append(("meets", a.label, b.label))
        for panel in (b for b in canvas.boxes if b.kind == "panel"):
            if not _apart(a, panel, GAP) and not _inside(a, panel):
                out.append(("crosses the edge of", a.label, panel.label))
        for line in (b for b in canvas.boxes if b.kind == "rule"):
            if not _apart(a, line):
                out.append(("crosses a line", a.label))
    return out
