#!/usr/bin/env python3
"""Draw the front-page pictures from the projects' own data and code.

    python docs/grid/make_grid.py                    # all of them, into docs/grid
    python docs/grid/make_grid.py audio espresso     # only these

Every tile is 840 x 504 px. NAME.png is for wide screens, where it is shown about 390 px wide. NAME-phone.png is
for narrow ones, about 150 px wide: the same data without heading and axis texts, and with fewer and larger words.
Tiles with a plain background also come for the dark theme (NAME-dark.png, NAME-phone-dark.png); tiles that are
dark by nature, and the black and white panel, do not need that. The README picks the right one with <picture>.
Keep the wide dark <source> first there: for a reader with a fixed dark theme GitHub makes every source that names
the dark scheme match at any width, so a phone tile in front would show up on wide screens.
GitHub caches pictures by name: give a changed tile a new name once the old one has been published.

Where each picture comes from (nothing is typed in from a screenshot):
  applied-ml        results/summary.json of the Listening Panel
  comp-materials    band edges read from gate_stack.py of the band-diagram kit
  epaper-running    the first page of the e-paper home screen, pixel for pixel
  ai-tooling        the real answers of email-send-guard/guard.py to three commands (only read, never run)
  characterization  the flawed example fit that ships with xpslint, and what xpslint says about it
  espresso          the Londinium table in the machine-drift case study
  audio             the seeded demo clip, analyzed by noise_monitor.py
  medical-imaging   the public MNI152 template that ships with nilearn (its copyright notice, which must stay with
                    every copy, is in medical-imaging/dicom-mri-toolkit/README.md)
  claude-skills     the gate-stack example of the academic-svg skill, fewer and larger labels
  3d-printing       has its own script, make_parts_render.py

Needs Python 3.11+, numpy, matplotlib, pillow, nilearn, playwright (Chromium, only for the SVG tile).
"""
import argparse
import ast
import base64
import contextlib
import importlib.util
import io
import json
import logging
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import tomllib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
FONTS = REPO / "hardware-tools/epaper-home-screen/epaper_home/fonts"      # Inter, SIL OFL

W, H, DPI = 840, 504, 100
TITLE, SUB, LABEL = 46, 33, 37            # text sizes in tile pixels
PHONE = 60                                # and on the phone tiles, where 60 px come out at 11
LIGHT = dict(name="", bg="#f6f8fa", ink="#1f2328", mute="#59636e", rule="#d1d9e0", on="#ffffff",
             blue="#1f6feb", orange="#c94f07", teal="#0b8073", red="#cf222e", fill=0.20)
DARK = dict(name="-dark", bg="#151b23", ink="#f0f6fc", mute="#9198a1", rule="#3d444d", on="#0d1117",
            blue="#5ea2ff", orange="#ff9549", teal="#3cc7b4", red="#ff7b72", fill=0.26)
THEMES = (LIGHT, DARK)
VIEWS = [(t, phone) for phone in (False, True) for t in THEMES]


# ---------------------------------------------------------------- plumbing
def px(size):
    """Font size in points for a text size given in tile pixels."""
    return size * 72 / DPI


def setup_font():
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)      # it reports every fallback font
    for ttf in FONTS.glob("Inter-*.ttf"):
        fm.fontManager.addfont(str(ttf))
    plt.rcParams.update({"font.family": "Inter", "font.weight": 500, "mathtext.fontset": "custom",
                         "mathtext.rm": "Inter:semibold", "mathtext.it": "Inter:semibold",
                         "mathtext.bf": "Inter:bold"})


def canvas(color):
    return plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=color)


def tile(theme, title, sub, box, phone=False):
    """A figure with its title, a smaller second line, and axes without frame or ticks. Phone: only the axes."""
    fig = canvas(theme["bg"])
    if not phone:
        heading(fig, title, theme["ink"], sub, theme["mute"])
    ax = fig.add_axes(box, facecolor="none")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set(xticks=[], yticks=[])
    return fig, ax


def heading(fig, text, color, sub="", sub_color="none"):
    fig.text(0.05, 0.905, text, fontsize=px(TITLE), fontweight="semibold", color=color, va="center")
    fig.text(0.05, 0.808, sub, fontsize=px(SUB), color=sub_color, va="center")


def save(fig, name, phone=False, theme=LIGHT):
    path = OUT / f"{name}{'-phone' if phone else ''}{theme['name']}.png"
    fig.savefig(path, dpi=DPI, facecolor=fig.get_facecolor(), metadata={"Software": None})
    plt.close(fig)
    squeeze(path)


def squeeze(path):
    """Palette PNG: a third of the size, no visible change on flat charts."""
    Image.open(path).convert("RGB").quantize(256, dither=Image.Dither.NONE).save(path, optimize=True)
    print(f"{path.name:28s} {path.stat().st_size / 1024:4.0f} KB")


def pseudo_voigt(x, peak):
    """The declared center, width, mix and area of one component of an xpslint fit file."""
    d, w, m = x - peak["binding_energy"], peak["fwhm"], peak["gl_mix"]
    gauss = np.exp(-4 * np.log(2) * (d / w) ** 2) * 2 * np.sqrt(np.log(2) / np.pi) / w
    lorentz = (w / 2 / np.pi) / (d ** 2 + (w / 2) ** 2)
    return peak["area"] * ((1 - m) * gauss + m * lorentz)


# ---------------------------------------------------------------- the tiles
def applied_ml():
    systems = json.loads((REPO / "applied-ml/listening-panel/results/summary.json").read_text())["systems"]
    listeners = sorted((s for s in systems.values() if s["kind"] == "zero-shot listener"),
                       key=lambda s: s["macro_f1"])
    cheap, frontier = listeners[:3], listeners[3:]
    assert max(s["usd_per_1000"] for s in cheap) < min(s["usd_per_1000"] for s in frontier)
    trained = [systems[k]["macro_f1"] for k in ("probe_hubert_human", "probe_wavlm_human", "finetune_wavlm")]
    for t, phone in VIEWS:
        fig, ax = tile(t, "Who labels audio better?", "macro-F1 on 381 clips, higher is better",
                       (0.02, 0.04, 0.96, 0.92) if phone else (0.115, 0.235, 0.855, 0.49), phone)
        ax.axhspan(min(trained) - 0.006, max(trained) + 0.006, color=t["teal"], lw=0)
        for group, color in ((frontier, t["orange"]), (cheap, t["mute"])):
            for s in group:
                ax.plot([s["usd_per_1000"]] * 2, s["ci"], color=color, lw=9 if phone else 5, alpha=0.45,
                        solid_capstyle="round")
                ax.plot(s["usd_per_1000"], s["macro_f1"], "o", color=color, ms=28 if phone else 17, mec=t["bg"], mew=2)
        ax.set_xscale("log")
        ax.minorticks_off()
        ax.set(xlim=(0.19, 21), ylim=(0.30, 0.80), xticks=[])
        words = dict(fontweight="semibold", fontsize=px(PHONE if phone else LABEL))
        if phone:
            ax.text(3.0, 0.728, "3 frontier\nmodels", color=t["orange"], ha="right", va="center", linespacing=1.05, **words)
            ax.text(21, min(trained) - 0.028, "trained on\nhuman labels", color=t["teal"], ha="right", va="top",
                    linespacing=1.05, **words)
            save(fig, "applied-ml", phone, t)
            continue
        ax.text(21, min(trained) - 0.028, "small models trained\non 371 human labels", color=t["teal"], ha="right",
                va="top", linespacing=1.08, **words)
        ax.text(3.35, 0.722, "3 frontier models", color=t["orange"], ha="right", va="center", **words)
        ax.text(0.42, 0.612, "3 cheaper", color=t["mute"], ha="left", va="center",
                bbox=dict(fc=t["bg"], ec="none", pad=1), **words)                 # keeps the 0.6 line out of the words
        for y in (0.4, 0.6, 0.8):
            ax.axhline(y, xmax=0.42 if y == 0.4 else 1, color=t["rule"], lw=1.6, zorder=0)    # room for the words
            ax.text(-0.012, y, f"{y:.1f}", transform=ax.get_yaxis_transform(), ha="right", va="center",
                    fontsize=px(SUB), color=t["mute"])
        for x, label in ((0.25, "$0.25"), (1, "$1"), (4, "$4"), (15, "$15")):
            ax.text(x, 0.285, label.replace("$", r"\$"), ha="center", va="top", fontsize=px(SUB), color=t["mute"])
        fig.text(0.5425, 0.080, "price per 1,000 clips", ha="center", va="center", fontsize=px(SUB), color=t["mute"])
        save(fig, "applied-ml", phone, t)


def comp_materials():
    tree = ast.parse((REPO / "computational-materials/band-diagram-kit/gate_stack.py").read_text())
    mats = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Material":
            kw = {k.arg: k.value for k in node.keywords}
            mats.append((ast.literal_eval(node.args[0]), *(ast.literal_eval(kw[k]) for k in ("e_cb", "e_vb"))))
    si = mats[0][1]
    assert [m[0] for m in mats][:2] == ["Si", "SiO$_2$"] and len(mats) == 5
    for t, phone in VIEWS:
        fig, ax = tile(t, "Which oxides stop electrons?", "barrier above silicon, in eV",
                       (0.02, 0.02, 0.96, 0.96) if phone else (0.03, 0.02, 0.94, 0.745), phone)
        half = 0.45 if phone else 0.40                                        # half the width of a bar
        rule, end, dash = si + 1, 4 + half + 0.02, dict(lw=5 if phone else 3.6, ls=(0, (2, 1.5)))
        start = -half - 0.02
        for i, (name, cb, vb) in enumerate(mats):
            passes = cb - si > 1
            color = t["blue"] if i == 0 else t["teal"] if passes else t["orange"]
            ax.bar(i, cb - vb, bottom=vb, width=2 * half, color=color, lw=0)
            inside = dict(ha="center", color=t["on"], fontsize=px(46 if phone else LABEL + 1), fontweight="bold")
            if i == 0:
                ax.text(i, (cb + vb) / 2, name, va="center", **inside)
                continue
            if passes:                                                    # the rule line changes its color on a bar
                ax.plot([start, i - half], [rule] * 2, color=t["ink"], **dash)
                ax.plot([i - half, i + half], [rule] * 2, color=t["on"], **dash)
                start = i + half
            if not phone:
                under_rule = si + 0.72 if cb - 1.2 < rule < cb else cb - 0.25     # the line must not cross a number
                ax.text(i, under_rule, f"+{cb - si:.2f}", va="top", **inside)
            ax.text(i, vb + 0.38, name, va="baseline", **inside)
            ax.text(i, vb - 0.22, "yes" if passes else "no", color=color, fontsize=px(PHONE if phone else LABEL + 5),
                    fontweight="bold", ha="center", va="top")
        ax.plot([start, end], [rule] * 2, color=t["ink"], **dash)
        ax.text(end, rule + 0.2, "1 eV rule", color=t["ink"], fontsize=px(PHONE if phone else LABEL),
                fontweight="semibold", ha="right", va="bottom")
        ax.set(xlim=(-end + 3.97, end + 0.03), ylim=(-11.75, -0.6))
        save(fig, "comp-materials", phone, t)


def epaper_running():
    page = Image.open(REPO / "hardware-tools/epaper-home-screen/images/normal/1-running.png").convert("RGB")
    page = page.resize((800, 480), Image.Resampling.NEAREST)              # its README pictures are pixel-doubled
    part = page.crop((8, 64, 400, 300)).resize((784, 472), Image.Resampling.NEAREST)      # what is running now
    for phone in (False, True):
        im = Image.new("RGB", (W, H), "#2b2f36")                          # the bezel
        if phone:
            im.paste("white", (16, 16, W - 16, H - 16))
            im.paste(part, (28, 16))
        else:
            im.paste(page, (20, 12))
        path = OUT / f"epaper-running{'-phone' if phone else ''}.png"
        im.save(path)
        squeeze(path)


def ai_tooling():
    guard = REPO / "ai-tooling/email-send-guard/guard.py"
    said = []
    for command in ("gws gmail +send --draft", "gws gmail +send", "git commit -m 'send report'"):
        run = subprocess.run([sys.executable, "-B", str(guard), "--check", command], capture_output=True, text=True)
        answer = run.stdout.strip()                                       # "allow", or "BLOCK: <reason>" in full
        print("   ", command, "->", answer)
        assert (run.returncode == 0) == (answer == "allow")
        said.append((command, answer, "#3fb950" if answer == "allow" else "#ff7b72"))
    mono = dict(family="DejaVu Sans Mono", va="center", parse_math=False)

    fig = canvas(DARK["bg"])
    heading(fig, "May the agent run this?", DARK["ink"])
    y = 0.745
    for command, answer, color in said:
        fig.text(0.05, y, "$", color="#7d8590", fontsize=px(38), **mono)
        fig.text(0.105, y, command, color="#e6edf3", fontweight=500, fontsize=px(38), **mono)
        for line in textwrap.wrap(answer, 31):
            y -= 0.096
            fig.text(0.105, y, line, color=color, fontweight="bold", fontsize=px(38), **mono)
        y -= 0.122
    save(fig, "ai-tooling")

    fig = canvas(DARK["bg"])
    for y, (command, answer, color) in zip((0.86, 0.36), said):           # the two that differ in one flag
        fig.text(0.045, y, command, color="#e6edf3", fontweight=500, fontsize=px(55), **mono)
        fig.text(0.045, y - 0.19, answer.split(":")[0], color=color, fontweight="bold", fontsize=px(92), **mono)
    save(fig, "ai-tooling", phone=True)


def characterization():
    kit = REPO / "advanced-materials-characterization/xpslint"
    fit = kit / "examples/questionable_TiO2_Ti2p.toml"
    sys.path.insert(0, str(kit / "src"))
    from xpslint.cli import main as xpslint
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        xpslint(["check", "--format", "json", str(fit)])
    found = {d["code"]: d for d in json.loads(said.getvalue())["diagnostics"]}
    ratio, wanted = float(found["SO001"]["observed"]), float(found["SO001"]["expected"].split()[0])
    # the three outcomes of the tool, one finding each: doublet ratio, peak width, energy reference
    lines = [(found["SO001"]["outcome"], "red", f"area ratio {ratio:.2f}, not {wanted:.2f}"),
             (found["FW001"]["outcome"], "orange", "width: no instrument data"),
             (found["CA001"]["outcome"], "blue", "state the energy basis")]
    assert [x[0] for x in lines] == ["fail", "cannot-check", "prompt"]
    peaks = tomllib.loads(fit.read_text())["spectrum"][0]["component"]
    be = np.linspace(454.4, 468.6, 1200)
    for t, phone in VIEWS:
        fig, ax = tile(t, "Does this peak fit hold up?", "xpslint on a synthetic example",
                       (0.02, 0.23, 0.96, 0.75) if phone else (0.05, 0.405, 0.90, 0.365), phone)
        for peak, color in zip(peaks, (t["orange"], t["teal"])):
            y = pseudo_voigt(be, peak)
            ax.fill_between(be, y, color=color, alpha=t["fill"] + 0.05, lw=0)
            ax.plot(be, y, color=color, lw=8 if phone else 4.5)
            ax.text(peak["binding_energy"], y.max() + 30, f"{'' if phone else 'area '}{peak['area']:.0f}", color=color,
                    fontsize=px(PHONE + 10 if phone else LABEL), fontweight="semibold", ha="center", va="baseline")
            top = y.max()                                                 # the last one is the tall one
        ax.axhline(0, color=t["mute"], lw=2)
        ax.set(xlim=(468.6, 454.4), ylim=(-8, top * 1.30))                      # binding energy runs from right to left
        if phone:
            fig.text(0.5, 0.115, f"ratio {ratio:.2f}, not {wanted:.2f}", fontsize=px(PHONE + 8), fontweight="bold",
                     color=t["red"], ha="center", va="center")
        else:
            for y, (word, color, text) in zip((0.325, 0.215, 0.105), lines):
                fig.text(0.05, y, word, fontsize=px(LABEL), fontweight="bold", color=t[color], va="center")
                fig.text(0.375, y, text, fontsize=px(LABEL), color=t["ink"], va="center")
        save(fig, "characterization", phone, t)


def espresso():
    md = (REPO / "espresso-gaggiuino/case-studies/2026-06-03-Machine-Drift-Analysis.md").read_text()
    table = md[md.index("### Londinium (256"):md.index("**Reading**")]
    rows = re.findall(r"^\|\s*\**([\d-]+)\**\s*\|\s*\**\d+\**\s*\|\s*\**([\d.]+)\**", table, re.M)
    assert len(rows) == 7 and rows[-1][0] == "600-649"
    y = np.array([float(r[1]) for r in rows])
    x = np.arange(7)
    for t, phone in VIEWS:
        fig, ax = tile(t, "Slower to 3 bar after shot 600", "median time, Londinium profile",
                       (0.03, 0.03, 0.94, 0.94) if phone else (0.06, 0.15, 0.88, 0.60), phone)
        k = 1.6 if phone else 1                                           # everything thicker on a phone
        ax.fill_between(x, 0, y, color=t["blue"], alpha=0.12, lw=0)
        ax.plot(x[:6], y[:6], "o-", color=t["blue"], lw=6 * k, ms=17 * k)
        ax.plot(x[5:], y[5:], color=t["orange"], lw=7 * k)
        ax.plot(x[5], y[5], "o", color=t["blue"], ms=17 * k)
        ax.plot(x[6], y[6], "o", color=t["orange"], ms=24 * k)
        ax.text(5.30 if phone else 5.50, y[6] + 0.02, f"{y[6]:.1f} s", color=t["orange"], fontsize=px(100 if phone else 62),
                fontweight="bold", ha="right", va="center")
        ax.text(5.0, y[5] - 0.45, f"{y[5]:.1f} s", color=t["blue"], fontsize=px(80 if phone else 48), fontweight="bold",
                ha="center", va="top")
        ax.axhline(0, color=t["rule"], lw=2)
        ax.set(xlim=(-0.25, 6.35) if phone else (-0.15, 6.2), ylim=(0, 5.55 if phone else 5.45))
        if phone:
            ax.text(0.25, 0.65, "time to 3 bar", color=t["ink"], fontsize=px(PHONE), fontweight="semibold", va="center")
        else:
            for at, ha, shots in ((0.06, "left", rows[0][0]), (0.94, "right", rows[-1][0])):
                fig.text(at, 0.075, f"shot IDs {shots}", color=t["mute"], fontsize=px(SUB), va="center", ha=ha)
        save(fig, "espresso", phone, t)


def audio():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "audio"
        work.mkdir()
        for f in ("make_synthetic_demo.py", "noise_monitor.py"):
            shutil.copy(REPO / "audio" / f, work / f)
        subprocess.run([sys.executable, "make_synthetic_demo.py"], cwd=work, check=True, capture_output=True)
        spec = importlib.util.spec_from_file_location("noise_monitor", work / "noise_monitor.py")
        nm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nm)
        x = nm.load_wav(work / "examples/demo-clips/20260316_093000.wav")
    t_s, db = nm.dbfs_timeline(x)
    events = nm.detect_events(t_s, db)
    st, f, s_db = nm.per_second(nm.spectrogram_arrays(x), len(x) // nm.SR)    # as the tool draws it
    print("    events (s):", [(round(a), round(b)) for a, b, *_ in events])
    assert len(events) == 3                                               # two hammer bursts and one saw segment

    for phone in (False, True):
        fig = canvas("#0b0714")
        if not phone:
            heading(fig, "Loud events in a synthetic clip", "#fdf3ea", "sound level above, spectrogram below", "#b9a9a0")
        low = fig.add_axes((0, 0, 1, 0.42))
        low.imshow(s_db, origin="lower", aspect="auto", extent=[0, len(st), f[0], f[-1]], cmap="magma",
                   vmin=np.percentile(s_db, 20), vmax=np.percentile(s_db, 99.5))
        top = fig.add_axes((0, 0.44, 1, 0.54 if phone else 0.31), facecolor="none")
        for a, b, *_ in events:
            top.axvspan(a, b, color="#ff9549", alpha=0.38, lw=0)
        top.plot(t_s, db, color="#ffd9b8", lw=8 if phone else 4)
        top.set_ylim(-64, -14)
        for (a, b, *_), name in zip(events[1:], ("hammer" if phone else "hammer \u00d72", "saw")):
            top.text(b + 4, -26 if name == "saw" else -33, name, color="#ffb37d", fontweight="semibold", va="center",
                     fontsize=px(PHONE - 6 if phone else LABEL))
        for ax in (top, low):
            ax.set_xlim(20, 250)
            ax.axis("off")
        save(fig, "audio", phone)


def medical_imaging():
    from nilearn.datasets import load_mni152_template
    img = load_mni152_template(resolution=1)
    vol, inv = np.asarray(img.dataobj), np.linalg.inv(img.affine)
    i, j, k = np.round(inv @ [26, 4, 2, 1]).astype(int)[:3]               # putamen, as in the toolkit's example
    hi = np.percentile(vol[vol > 0], 99.6)
    crops = []
    for a, (cx, cy) in ((vol[:, :, k].T, (i, j)), (vol[:, j, :].T, (i, k)), (vol[i, :, :].T, (j, k))):
        ys, xs = np.where(a > hi * 0.05)
        crops.append((a[ys.min():ys.max() + 1, xs.min():xs.max() + 1], cx - xs.min(), cy - ys.min()))
    for phone in (False, True):
        fig = canvas("black")
        if phone:
            fig.text(0.5, 0.11, "public template", fontsize=px(PHONE + 4), fontweight="semibold", color="#ffffff",
                     ha="center", va="center")
        else:
            heading(fig, "One point, three MRI planes", "#ffffff", "public brain template, not a patient", "#9198a1")
        edge, gap, middle = (16, 16, 0.60) if phone else (42, 26, 0.40)
        scale = (W - 2 * edge - 2 * gap) / sum(c[0].shape[1] for c in crops)     # one scale for all three slices
        x = edge
        for a, cx, cy in crops:
            h, w = a.shape
            ax = fig.add_axes((x / W, middle - h * scale / H / 2, w * scale / W, h * scale / H))
            ax.imshow(a, origin="lower", cmap="gray", vmin=0, vmax=hi, interpolation="bicubic", aspect="auto")
            ax.axis("off")
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):             # a cross with an open center, as in a viewer
                ax.plot([cx + 7 * dx, cx + 28 * dx], [cy + 7 * dy, cy + 28 * dy], color="#ff5a4f", lw=8 if phone else 5,
                        solid_capstyle="butt")
            x += w * scale + gap
        save(fig, "medical-imaging", phone)


def claude_skills():
    svg = (REPO / "claude-skills/academic-svg/examples/gate_stack.svg").read_text()
    # keep the drawing, the layer names and their leader lines; drop dimensions and the panel letter, shorten the callouts
    for layer, at in (("highk", 'x="414" y="193.5"&HfO&#8322;'), ("il", 'x="414" y="220.5"&SiO&#8322;'),
                      ("spacer", 'x="156" y="197" text-anchor="end"&Si&#8323;N&#8324;')):
        where, name = at.split("&", 1)
        svg = re.sub(rf'<g id="{layer}-callout">\s*(<polyline[^>]*/>).*?</g>',
                     rf'<g class="callout">\1<text {where} font-size="19" font-weight="600">{name}</text></g>', svg, flags=re.S)
    svg = re.sub(r'<g id="(gate-length|gatefill-callout)">.*?</g>', "", svg, flags=re.S)
    svg = re.sub(r"<text[^>]*(panel-label|annotation|dimension)[^>]*>.*?</text>", "", svg, flags=re.S)
    svg = re.sub(r'<rect width="600" height="400"[^>]*/>', "", svg)
    svg = svg.replace("-apple-system, sans-serif", "T").replace("<text ", '<text font-family="T" ')
    for old, new in (('font-size="10"', 'font-size="19"'), ('font-size="11"', 'font-size="24"'),
                     ("font-size: 12px", "font-size: 20px"), ('y="253"', 'y="257"'), ('y="201"', 'y="203.8"'),
                     ('y="172"', 'y="176.5"'), ('y="305"', 'y="303"'), ('x="150"', 'x="162"'), ('x="450"', 'x="438"'),
                     ("380,196 410,196", "380,187 410,187"), ("385,222 410,222", "385,214 410,214")):
        assert old in svg, old
        svg = svg.replace(old, new)
    wide = svg.replace('viewBox="0 0 600 400"', 'viewBox="93 145 414 178" width="756" height="325"')
    white = 'font-weight="600" fill="#FFFFFF" text-anchor="middle">'
    for old, new in (('viewBox="0 0 600 400"', 'viewBox="130 122 340 204" width="840" height="504"'),    # the phone tile
                     (f'x="162" y="257" font-size="19" {white}n&#8314; ', f'x="183" y="259" font-size="27" {white}'),
                     (f'x="438" y="257" font-size="19" {white}n&#8314; ', f'x="417" y="259" font-size="27" {white}'),
                     ('y="303"', 'y="308"'), ("p-Si substrate (100)", "p-Si substrate"),
                     ("font-size: 20px", "font-size: 28px"), ('font-size="24"', 'font-size="28"'),
                     ("232,205 195,190 160,190", "233,205 206,176"), ('x="156" y="197"', 'x="205" y="180"'),
                     ('x="414" y="193.5" font-size="19"', 'x="413" y="194" font-size="23"'),
                     ('x="414" y="220.5" font-size="19"', 'x="413" y="222" font-size="23"'),
                     ('text-anchor="end" font-size="19"', 'text-anchor="end" font-size="23"')):
        assert old in svg, old
        svg = svg.replace(old, new)
    faces = "".join("@font-face{font-family:T;font-weight:%d;src:url(data:font/ttf;base64,%s)}" % (
        weight, base64.b64encode((FONTS / f"Inter-{cut}.ttf").read_bytes()).decode())
        for weight, cut in ((500, "Medium"), (600, "SemiBold")))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H})
        for t, phone in VIEWS:
            head = "" if phone else (
                f'<div style="position:absolute;left:42px;top:{0.095 * H:.0f}px;transform:translateY(-50%);'
                f'font:600 {TITLE}px/1 T;color:{t["ink"]}">Drawn by a Claude Code skill</div>'
                f'<div style="position:absolute;left:42px;top:{0.192 * H:.0f}px;transform:translateY(-50%);'
                f'font:500 {SUB}px/1 T;color:{t["mute"]}">transistor cross-section, as SVG</div>')
            at, drawing = ("0;top:0", svg) if phone else ("42px;top:146px", wide)
            page.set_content(
                f"<style>{faces}.callout text{{fill:{t['ink']}}}.callout polyline{{stroke:{t['mute']};stroke-width:1.4}}</style>"
                f'<body style="margin:0;background:{t["bg"]}">{head}<div style="position:absolute;left:{at}">{drawing}</div>')
            page.evaluate("document.fonts.ready")
            path = OUT / f"claude-skills{'-phone' if phone else ''}{t['name']}.png"
            page.screenshot(path=str(path))
            squeeze(path)
        browser.close()


TILES = {"applied-ml": applied_ml, "comp-materials": comp_materials, "epaper-running": epaper_running,
         "ai-tooling": ai_tooling, "characterization": characterization, "espresso": espresso, "audio": audio,
         "medical-imaging": medical_imaging, "claude-skills": claude_skills}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tiles", nargs="*", metavar="tile", help=f"any of: {', '.join(TILES)} (default: all)")
    names = ap.parse_args().tiles or list(TILES)
    unknown = set(names) - set(TILES)
    if unknown:
        ap.error(f"no such tile: {', '.join(sorted(unknown))}")
    setup_font()
    for name in names:
        TILES[name]()


if __name__ == "__main__":
    main()
