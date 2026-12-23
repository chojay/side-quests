#!/usr/bin/env python3
"""Ray-trace the 3D-printing tile from the parts' own scripts.

    python docs/grid/make_parts_render.py --cad-python path/to/python     # light and dark, wide and phone

The script copies four project folders to a temporary place, runs each project's generator there
(the repo ships no meshes), loads the STLs it writes and renders them with soft shadows and
ambient occlusion. Nothing is modeled here: only position, color, light and camera. The tiles are
JPEGs: 256 palette colors are too few for four shaded parts. The phone tiles carry no words.

--cad-python is an interpreter with build123d, manifold3d and trimesh (the generators' needs).
This script needs numpy, pillow, trimesh and embreex.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from trimesh.ray.ray_pyembree import RayMeshIntersector

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
FONTS = REPO / "hardware-tools/epaper-home-screen/epaper_home/fonts"      # Inter, SIL OFL
W, H = 840, 504
TITLE, SUB = "Each part is a script", "render of four of them"
PARTS = {   # project folder: (command, mesh it writes)
    "kumiko-vent-covers": (["kumiko_vent_10x4_split_dovetail_edge_v2.py", "--piece", "both"],
                           "kumiko_vent_10x4_DOVETAIL_EDGE_v2_COMBINED.stl"),
    "microwave-rice-tower": (["rice_tower_v6.py"], "rice tower v6.stl"),
    "honeywell-locking-nut": (["locking_nut.py"], "locking_nut.stl"),
    "lg-washtower-drain-cup": (["lg_washtower_drain_bucket.py"], "lg_washtower_drain_cup.stl"),
}


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def build(cad_python, cache):
    out = {}
    for name, (cmd, stl) in PARTS.items():
        work = cache / name
        if not (work / stl).exists():
            shutil.copytree(REPO / "3d-printing/projects" / name, work, dirs_exist_ok=True)
            print("building", name)
            subprocess.run([str(cad_python), *cmd], cwd=work, check=True, capture_output=True)
        out[name] = trimesh.load(work / stl)
    return out


def rot(axis, deg):
    return trimesh.transformations.rotation_matrix(np.radians(deg), axis)


def scene(meshes):
    """Stand the parts on z = 0. Returns [(mesh, color name)]."""
    placed = []

    def put(name, color, transforms, x, y):
        m = meshes[name].copy()
        m.apply_translation(-m.bounds.mean(axis=0))
        for t in transforms:
            m.apply_transform(t)
        m.apply_translation([x, y, -m.bounds[0][2]])
        placed.append((m, color))

    X, Z = [1, 0, 0], [0, 0, 1]
    # vent cover: on its long edge, lattice face to the camera, leaning back a little
    put("kumiko-vent-covers", "blue", [rot(X, 90), rot(X, -14), rot(Z, -10)], -88, 20)
    put("microwave-rice-tower", "white", [rot(Z, 20)], 190, 40)
    put("honeywell-locking-nut", "orange", [rot(Z, 10)], 42, -128)
    put("lg-washtower-drain-cup", "teal", [rot(Z, 150)], -196, -112)
    return placed


def render(placed, theme, ss, seed=7):
    rng = np.random.default_rng(seed)
    mesh = trimesh.util.concatenate([m for m, _ in placed])
    part = np.concatenate([np.full(len(m.faces), i) for i, (m, _) in enumerate(placed)])
    tri = RayMeshIntersector(mesh, scale_to_box=False)
    normals, v0 = mesh.face_normals, mesh.vertices[mesh.faces[:, 0]]
    colors = np.array([srgb(theme["parts"][c]) for _, c in placed])
    bg = srgb(theme["bg"])

    eye, look = np.array(theme["eye"], float), np.array(theme["look"], float)
    fwd = look - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    tan = np.tan(np.radians(theme["fov"] / 2))
    sun = np.array([-0.45, -0.62, 0.95])
    sun /= np.linalg.norm(sun)
    acc = np.zeros((H * W, 3))
    for _ in range(ss):
        u = ((np.arange(W) + rng.random((H, W))) / W * 2 - 1) * tan
        v = (1 - (np.arange(H)[:, None] + rng.random((H, W))) / H * 2) * tan * H / W
        d = fwd + u[..., None] * right + v[..., None] * up
        d = (d / np.linalg.norm(d, axis=-1, keepdims=True)).reshape(-1, 3)
        o = np.broadcast_to(eye, d.shape)
        face = tri.intersects_first(o, d)
        hit = face >= 0
        t = np.full(len(d), np.inf)
        n = np.tile([0.0, 0.0, 1.0], (len(d), 1))
        f = face[hit]
        n[hit] = normals[f]
        t[hit] = np.einsum("ij,ij->i", v0[f] - eye, normals[f]) / np.einsum("ij,ij->i", d[hit], normals[f])
        floor = ~hit & (d[:, 2] < -1e-6)
        t[floor] = -eye[2] / d[floor, 2]
        col = np.tile(bg, (len(d), 1))
        on = hit | floor
        p = eye + d[on] * t[on, None]
        nn = n[on]
        flip = np.einsum("ij,ij->i", nn, d[on]) > 0
        nn[flip] *= -1
        p = p + nn * 0.05
        # one jittered sun ray and one cosine-weighted sky ray per sample
        s = sun + rng.normal(size=p.shape) * 0.045
        s /= np.linalg.norm(s, axis=1, keepdims=True)
        lit = ~tri.intersects_any(p, s)
        lam = np.clip(np.einsum("ij,ij->i", nn, s), 0, None) * lit
        a = nn + unit(rng, len(p))
        a /= np.linalg.norm(a, axis=1, keepdims=True)
        sky = np.ones(len(p))
        first = tri.intersects_first(p, a)
        sky[first >= 0] = 0.12
        sky[(first < 0) & (a[:, 2] < 0) & hit[on]] = 0.62            # light bounced off the floor
        light = theme["sun"] * lam + theme["sky"] * sky
        shade = np.empty((len(p), 3))
        h_on = hit[on]
        shade[h_on] = colors[part[face[on][h_on]]] * light[h_on, None]
        # floor: exactly the tile background where nothing shades it
        free = theme["sun"] * np.clip(sun[2], 0, None) + theme["sky"]
        shade[~h_on] = bg * (light[~h_on, None] / free)
        col[on] = shade
        acc += col
    img = (acc / ss).reshape(H, W, 3)
    img = np.clip(img, 0, 1)
    img = np.where(img <= 0.0031308, img * 12.92, 1.055 * img ** (1 / 2.4) - 0.055)
    return Image.fromarray((img * 255 + 0.5).astype(np.uint8))


def unit(rng, n):
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


CAMERA = dict(eye=(20, -1180, 440), look=(2, 0, 137), fov=32)
THEMES = {
    "3d-printing": dict(CAMERA, bg="#f6f8fa", ink="#1f2328", mute="#59636e", sun=0.95, sky=0.55,
                        parts=dict(blue="#2f6fd0", white="#e6e2d8", orange="#e8772e", teal="#1fa08f")),
    "3d-printing-dark": dict(CAMERA, bg="#151b23", ink="#f0f6fc", mute="#9198a1", sun=0.95, sky=0.50,
                             parts=dict(blue="#3f82e6", white="#e6e2d8", orange="#f0833a", teal="#27b3a0")),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cad-python", type=Path, default=Path(sys.executable))
    ap.add_argument("--cache", type=Path, help="keep the built meshes here (default: a temporary folder)")
    ap.add_argument("--samples", type=int, default=160)
    args = ap.parse_args()
    title = ImageFont.truetype(str(FONTS / "Inter-SemiBold.ttf"), 46)
    small = ImageFont.truetype(str(FONTS / "Inter-Medium.ttf"), 33)
    with tempfile.TemporaryDirectory() as tmp:
        placed = scene(build(args.cad_python.expanduser(), args.cache or Path(tmp)))
        for name, theme in THEMES.items():
            im = render(placed, theme, args.samples)
            save(im, name.replace("printing", "printing-phone"))
            draw = ImageDraw.Draw(im)
            draw.text((42, 48), TITLE, font=title, fill=theme["ink"], anchor="lm")
            draw.text((42, 97), SUB, font=small, fill=theme["mute"], anchor="lm")
            save(im, name)


def save(im, name):
    path = OUT / f"{name}.jpg"
    im.save(path, quality=90, subsampling=0, optimize=True)
    print(f"{path.name:28s} {path.stat().st_size / 1024:4.0f} KB")


if __name__ == "__main__":
    main()
