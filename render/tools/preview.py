"""Local composition preview: a crude numpy ray-march of the terrain from the camera path.

No Blender, no GPU. It only shows silhouettes, horizon, the cloud belt and box stand-ins for
the set pieces, so framing can be judged before spending GPU time. Output: /tmp/olympus_preview.jpg
"""
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "olympus"))
import world as W  # noqa: E402

LENS_MM, SENSOR_MM = 26.0, 36.0
RES = (384, 216)
SUN_AZ, SUN_EL = np.radians(-35.0), np.radians(6.0)


def build_grids():
    t = time.time()
    fx = np.arange(-400.0, 2600.0 + 1, 2.5)
    fy = np.arange(-3400.0, 1200.0 + 1, 2.5)
    fz = W.height(fx[:, None], fy[None, :])
    cx = np.arange(-7000.0, 9000.0 + 1, 40.0)
    cy = np.arange(-9000.0, 7000.0 + 1, 40.0)
    cz = W.height(cx[:, None], cy[None, :], detail=False)
    print("grids built in %.1fs" % (time.time() - t))
    return (fx, fy, fz), (cx, cy, cz)


def sample(grid, x, y):
    gx, gy, gz = grid
    u = (x - gx[0]) / (gx[1] - gx[0])
    v = (y - gy[0]) / (gy[1] - gy[0])
    inside = (u >= 0) & (u < len(gx) - 1) & (v >= 0) & (v < len(gy) - 1)
    u = np.clip(u, 0, len(gx) - 1.001)
    v = np.clip(v, 0, len(gy) - 1.001)
    i = u.astype(np.int64)
    j = v.astype(np.int64)
    a = u - i
    b = v - j
    z = (gz[i, j] * (1 - a) + gz[i + 1, j] * a) * (1 - b) + (gz[i, j + 1] * (1 - a) + gz[i + 1, j + 1] * a) * b
    return z, inside


def terrain(fine, coarse, x, y):
    zf, inside = sample(fine, x, y)
    zc, _ = sample(coarse, x, y)
    return np.where(inside, zf, zc)


def boxes():
    """Stand-ins for the set pieces: (min xyz, max xyz, colour)."""
    out = []
    marble = (0.93, 0.90, 0.84)
    for y in (-7.0, -2.4, 2.4, 7.0):                               # gate columns
        out.append(((-0.6, y - 0.6, 0.0), (0.6, y + 0.6, 8.0), marble))
    out.append(((-1.0, -8.2, 8.0), (1.0, 8.2, 11.4), marble))       # gate entablature + pediment
    for s in W.SEGMENTS:                                            # columns on the landings
        if s["kind"] == "flat" and (s["x1"] - s["x0"]) <= 26:
            xc = 0.5 * (s["x0"] + s["x1"])
            for dx in (-5.0, 0.0, 5.0):
                for y in (-8.5, 8.5):
                    out.append(((xc + dx - 0.5, y - 0.5, s["z0"]), (xc + dx + 0.5, y + 0.5, s["z0"] + 7.5), marble))
    out.append(((1357.0, -7.5, 700.0), (1420.0, 23.5, 713.5), marble))   # temple body
    out.append(((1355.0, -8.5, 713.5), (1422.0, 24.5, 718.5), (0.86, 0.80, 0.70)))   # roof
    out.append(((1349.0, -15.0, 708.0), (1351.0, -13.0, 710.0), (1.0, 0.78, 0.25)))  # dodecahedron
    out.append(((1346.0, -17.0, 700.0), (1350.0, -11.0, 701.6), marble))             # podium
    return out


def render(fine, coarse, u):
    st = W.camera_state(u)
    pos, fwd = st["pos"], st["fwd"]
    right = np.cross(fwd, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    w, h = RES
    half_w = 0.5 * SENSOR_MM / LENS_MM
    px = (np.arange(w) + 0.5) / w * 2 - 1
    py = 1 - (np.arange(h) + 0.5) / h * 2
    PX, PY = np.meshgrid(px, py)
    d = fwd[None, None, :] + PX[..., None] * half_w * right + PY[..., None] * half_w * h / w * up
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    d = d.reshape(-1, 3)
    n = d.shape[0]
    t_hit = np.full(n, np.inf)
    active = np.ones(n, dtype=bool)
    t = np.full(n, 0.6)
    for _ in range(620):
        idx = np.nonzero(active)[0]
        if idx.size == 0:
            break
        p = pos[None, :] + d[idx] * t[idx, None]
        zt = np.maximum(terrain(fine, coarse, p[:, 0], p[:, 1]), W.SEA_Z)
        hit = p[:, 2] <= zt
        t_hit[idx[hit]] = t[idx[hit]]
        active[idx[hit]] = False
        gone = t[idx] > 14000.0
        active[idx[gone]] = False
        t[idx] = t[idx] * 1.014 + 0.35
    sun = np.array([np.cos(SUN_EL) * np.cos(SUN_AZ), np.cos(SUN_EL) * np.sin(SUN_AZ), np.sin(SUN_EL)])
    col = np.zeros((n, 3))
    sky_t = np.clip(d[:, 2] * 2.2 + 0.1, 0, 1)[:, None]
    glow = np.clip(d @ sun, 0, 1)[:, None] ** 6
    sky = (1 - sky_t) * np.array([0.98, 0.80, 0.62]) + sky_t * np.array([0.42, 0.58, 0.82]) + glow * np.array([0.5, 0.35, 0.15])
    col[:] = sky
    hm = np.isfinite(t_hit)
    p = pos[None, :] + d[hm] * t_hit[hm, None]
    e = 2.0
    zx = terrain(fine, coarse, p[:, 0] + e, p[:, 1]) - terrain(fine, coarse, p[:, 0] - e, p[:, 1])
    zy = terrain(fine, coarse, p[:, 0], p[:, 1] + e) - terrain(fine, coarse, p[:, 0], p[:, 1] - e)
    nrm = np.stack([-zx, -zy, np.full_like(zx, 2 * e)], axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    lam = np.clip(nrm @ sun, 0, 1) * 0.9 + 0.28 + 0.2 * nrm[:, 2]
    slope = 1 - nrm[:, 2]
    base = np.where((slope > 0.3)[:, None], np.array([0.62, 0.60, 0.56]), np.array([0.36, 0.42, 0.24]))
    base = np.where(((p[:, 2] > 430) & (slope < 0.45))[:, None], np.array([0.95, 0.96, 1.0]), base)
    sea = p[:, 2] <= W.SEA_Z + 0.05
    base = np.where(sea[:, None], np.array([0.25, 0.42, 0.55]), base)
    c = base * lam[:, None]
    # set-piece boxes
    tb = np.full(n, np.inf)
    cb = np.zeros((n, 3))
    for bmin, bmax, bc in boxes():
        bmin = np.array(bmin)
        bmax = np.array(bmax)
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = (bmin - pos) / d
            t2 = (bmax - pos) / d
        tn = np.max(np.minimum(t1, t2), axis=1)
        tf = np.min(np.maximum(t1, t2), axis=1)
        ok = (tf >= np.maximum(tn, 0.0)) & (tn < tb) & (tn > 0)
        tb = np.where(ok, tn, tb)
        cb[ok] = bc
    t_all = t_hit.copy()
    col[hm] = c
    bx = tb < t_all
    col[bx] = cb[bx] * 0.9
    t_all = np.minimum(t_all, tb)
    fog = 1 - np.exp(-np.where(np.isfinite(t_all), t_all, 0) / 4200.0)
    col = np.where(np.isfinite(t_all)[:, None], col * (1 - fog[:, None]) + sky * fog[:, None], col)
    # cloud belt: a slab between CLOUD_Z0..Z1 around the mountain
    z0, z1 = W.CLOUD_Z0, W.CLOUD_Z1
    with np.errstate(divide="ignore", invalid="ignore"):
        ta = (z0 - pos[2]) / d[:, 2]
        tb2 = (z1 - pos[2]) / d[:, 2]
    tin = np.minimum(ta, tb2)
    tout = np.maximum(ta, tb2)
    if z0 <= pos[2] <= z1:
        tin = np.zeros(n)
    tin = np.maximum(tin, 0)
    seg = np.clip(np.minimum(tout, np.where(np.isfinite(t_all), t_all, 1e9)) - tin, 0, None)
    seg = np.where(tout > 0, seg, 0)
    pc = pos[None, :] + d * tin[:, None]
    inside = (pc[:, 0] > 150) & (pc[:, 1] > -1150) & (pc[:, 0] < 3200) | (pos[2] > z0)
    a = (1 - np.exp(-seg * 0.06)) * inside
    col = col * (1 - a[:, None]) + np.array([0.93, 0.93, 0.95]) * a[:, None]
    return (np.clip(col, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8).reshape(h, w, 3)


def main():
    us = [float(a) for a in sys.argv[1:]] or [0.0, 0.03, 0.08, 0.14, 0.22, 0.30, 0.35, 0.42, 0.50, 0.58, 0.66, 0.74, 0.82, 0.90, 0.95, 1.0]
    fine, coarse = build_grids()
    cols = 4
    rows = (len(us) + cols - 1) // cols
    w, h = RES
    sheet = Image.new("RGB", (cols * w, rows * (h + 16)), (16, 16, 18))
    for k, u in enumerate(us):
        t = time.time()
        im = Image.fromarray(render(fine, coarse, u))
        d = ImageDraw.Draw(im)
        # where the UI card sits on desktop
        d.rectangle([int(w * 0.316), int(h * 0.2), int(w * 0.684), int(h * 0.85)], outline=(255, 60, 60))
        sheet.paste(im, ((k % cols) * w, (k // cols) * (h + 16)))
        ImageDraw.Draw(sheet).text(((k % cols) * w + 4, (k // cols) * (h + 16) + h + 2), "u=%.2f  %.1f MOHS" % (u, 50 * u), fill=(255, 255, 255))
        print("u=%.2f %.1fs" % (u, time.time() - t))
    sheet.save("/tmp/olympus_preview.jpg", quality=88)
    print("saved", sheet.size)


main()
