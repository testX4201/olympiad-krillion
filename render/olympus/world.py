"""Mount Olympus layout: terrain height function, the route up the mountain, and the camera path.

Pure numpy so it runs both in Blender's Python and in a plain interpreter for checks.
Units are metres, right-handed, +z up. +x runs along the route from the gate (x=0) to the summit
temple. +y is the mountain side, which is on the LEFT when facing up the route; -y is the open
side on the right (the drop, the coastal plain and the sea).
Progress u in [0,1] maps linearly to 0..50 MOHS.
"""
import numpy as np

SEED = 20261130

# ----------------------------------------------------------------------------- layout
X_CAM0, X_CAM1 = -46.0, 1322.0          # camera x at u=0 and u=1
PLATEAU_Z = 700.0
PLATEAU_C = (1392.0, 0.0)
PLATEAU_R = 88.0
CLOUD_Z0, CLOUD_Z1 = 190.0, 285.0       # cloud belt bottom / top
SEA_Z = -14.0
ZONES = [  # (name, u0, u1)
    ("Foothills", 0.0, 0.1), ("The Marble Stair", 0.1, 0.3), ("Cloud Sea", 0.3, 0.5),
    ("High Crags", 0.5, 0.7), ("Among the Stars", 0.7, 0.9), ("Summit of Olympus", 0.9, 1.0),
]

# Route long profile from the gate, as (kind, length, rise). "flat" pieces are landings and terraces.
_SEGMENT_SPEC = [
    ("ramp", 40.0, 2.5), ("ramp", 58.0, 13.5),
    ("flat", 17.0, 0.0), ("stair", 52.0, 33.75), ("flat", 17.0, 0.0), ("stair", 52.0, 33.75),
    ("flat", 17.0, 0.0), ("stair", 52.0, 33.75), ("flat", 17.0, 0.0), ("stair", 52.0, 33.75),
    ("flat", 22.0, 0.0),                                    # terrace at the edge of the mist
    ("path", 100.0, 66.0), ("flat", 14.0, 0.0), ("path", 96.0, 68.0), ("path", 22.0, 12.0),
    ("flat", 26.0, 0.0),                                    # balcony above the cloud sea
    ("path", 110.0, 80.0), ("flat", 14.0, 0.0), ("path", 120.0, 92.0), ("flat", 18.0, 0.0),
    ("path", 120.0, 84.0), ("flat", 14.0, 0.0), ("path", 130.0, 86.0),
    ("flat", 22.0, 0.0),                                    # terrace under the stars
    ("stair", 88.0, 61.0),                                  # last stair to the summit
    ("flat", 210.0, 0.0),
]


def _build_segments():
    segs, x, z = [], 0.0, 0.0
    for kind, length, rise in _SEGMENT_SPEC:
        segs.append({"kind": kind, "x0": x, "x1": x + length, "z0": z, "z1": z + rise})
        x += length
        z += rise
    return segs


SEGMENTS = _build_segments()
assert abs(SEGMENTS[-1]["z1"] - PLATEAU_Z) < 1e-6, SEGMENTS[-1]

_PX = np.array([-9000.0, -700.0, -150.0] + [s["x0"] for s in SEGMENTS] + [SEGMENTS[-1]["x1"], 9000.0])
_PZ = np.array([-2.0, -2.0, -0.8] + [s["z0"] for s in SEGMENTS] + [SEGMENTS[-1]["z1"], PLATEAU_Z])


def route_z_raw(x):
    """Exact piecewise-linear route height (what stairs and paving are built on)."""
    return np.interp(x, _PX, _PZ)


_TAB_X = np.arange(-1200.0, 1800.0 + 0.25, 0.25)


def _gauss_smooth(v, sigma_samples):
    r = int(4 * sigma_samples) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_samples) ** 2)
    k /= k.sum()
    return np.convolve(np.pad(v, r, mode="edge"), k, mode="valid")


_TAB_Z = _gauss_smooth(route_z_raw(_TAB_X), 1.2 / 0.25)       # terrain under the route: corners eased
_TAB_ZC = _gauss_smooth(route_z_raw(_TAB_X), 26.0 / 0.25)     # camera reference: flights averaged out


def route_z(x):
    return np.interp(x, _TAB_X, _TAB_Z)


def route_z_cam(x):
    return np.interp(x, _TAB_X, _TAB_ZC)


def _ctrl(x, pts):
    p = np.asarray(pts, dtype=np.float64)
    return np.interp(x, p[:, 0], p[:, 1])


_CTRL_CACHE = {}


def _ctrl_s(u, pts, sigma=0.014):
    """Like _ctrl, but with the corners rounded off, so the camera never changes speed or turn rate abruptly."""
    key = (tuple(tuple(float(v) for v in q) for q in pts), sigma)
    tab = _CTRL_CACHE.get(key)
    if tab is None:
        du = 0.0005
        uu = np.arange(-0.2, 1.2 + du, du)
        tab = (uu, _gauss_smooth(_ctrl(uu, pts), sigma / du))
        _CTRL_CACHE[key] = tab
    return np.interp(u, tab[0], tab[1])


def half_width(x):
    """Half width of the flat route band."""
    w = _ctrl(x, [(-700, 26), (-24, 26), (-2, 12), (98, 8), (115, 6), (374, 6), (400, 3.4), (1195, 3.4),
                  (1205, 7), (1290, 7), (1300, 60)])
    for s in SEGMENTS:
        if s["kind"] == "flat" and s["x1"] < 1290 and (s["x1"] - s["x0"]) <= 26:
            c = 0.5 * (s["x0"] + s["x1"])
            w = w + 5.5 * np.exp(-0.5 * ((x - c) / (0.6 * (s["x1"] - s["x0"]))) ** 2)
    return w


def paved(x):
    """1 where the route is built (forecourt, ramp, stairs, terraces, summit), 0 where it is a rough trail."""
    x = np.asarray(x, dtype=np.float64)
    return np.ones_like(x)          # the marble way now runs the whole height of the mountain


def wall_height(x):
    return _ctrl(x, [(-900, 14), (-100, 22), (0, 30), (98, 46), (240, 82), (374, 100), (520, 122), (650, 112),
                     (800, 132), (926, 112), (1060, 92), (1190, 58), (1262, 16), (1296, 0), (1400, 0)])


# ----------------------------------------------------------------------------- noise
def _hash(ix, iy, seed):
    h = (ix.astype(np.uint32) * np.uint32(0x27D4EB2D)) ^ (iy.astype(np.uint32) * np.uint32(0x165667B1))
    h = h ^ np.uint32((seed * 0x9E3779B1) & 0xFFFFFFFF)
    h ^= h >> np.uint32(15)
    h *= np.uint32(0x2C1B3C6D)
    h ^= h >> np.uint32(12)
    h *= np.uint32(0x297A2D39)
    h ^= h >> np.uint32(15)
    return h


def perlin(x, y, seed=0):
    """Gradient noise in about [-1, 1]."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x0 = np.floor(x)
    y0 = np.floor(y)
    fx = x - x0
    fy = y - y0
    ix = x0.astype(np.int64)
    iy = y0.astype(np.int64)

    def g(jx, jy, dx, dy):
        a = _hash(jx, jy, seed).astype(np.float64) * (2.0 * np.pi / 4294967296.0)
        return np.cos(a) * dx + np.sin(a) * dy

    u = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    v = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    n00 = g(ix, iy, fx, fy)
    n10 = g(ix + 1, iy, fx - 1.0, fy)
    n01 = g(ix, iy + 1, fx, fy - 1.0)
    n11 = g(ix + 1, iy + 1, fx - 1.0, fy - 1.0)
    return ((n00 + u * (n10 - n00)) * (1.0 - v) + (n01 + u * (n11 - n01)) * v) * 1.4142


def fbm(x, y, octaves, seed, lac=2.03, gain=0.5):
    out = 0.0
    amp, f, norm = 1.0, 1.0, 0.0
    for i in range(octaves):
        out = out + amp * perlin(x * f, y * f, seed + 31 * i)
        norm += amp
        amp *= gain
        f *= lac
    return out / norm


def ridged(x, y, octaves, seed, lac=2.07, gain=0.5):
    """Ridged multifractal in [0, 1], sharp crests."""
    out = 0.0
    amp, f, norm = 1.0, 1.0, 0.0
    w = 1.0
    for i in range(octaves):
        r = 1.0 - np.abs(perlin(x * f, y * f, seed + 17 * i))
        r = r * r
        out = out + amp * r * w
        w = np.clip(r * 1.6, 0.0, 1.0)
        norm += amp
        amp *= gain
        f *= lac
    return out / norm


def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smin(a, b, k):
    return -k * np.logaddexp(-a / k, -b / k)


def smax(a, b, k):
    return k * np.logaddexp(a / k, b / k)


def _terrace(z, x, y, band, k, seed):
    """Pushes a slope towards cliff bands and ledges that follow the contours (rock strata).
    k in [0, 1] is how far: 0 leaves the slope alone, 1 makes the ledges level. `band` is the typical
    thickness of a bed; the beds are deliberately uneven (some twice as thick as others) and wander up
    and down across the mountain, because evenly spaced level steps read as a ziggurat, not as rock."""
    w = 1.1 * fbm(x / 330.0, y / 330.0, 2, seed) + 0.3 * fbm(x / 47.0, y / 47.0, 2, seed + 1)
    t = z / band + w + 0.85 * perlin(z / (2.6 * band), 0.37 + 0.0 * z, seed + 2) + 0.3 * perlin(z / (0.9 * band), 3.1 + 0.0 * z, seed + 3)
    f = t - np.floor(t)
    patchy = 0.3 + 0.7 * smoothstep(fbm(x / 410.0, y / 410.0, 2, seed + 4), -0.35, 0.25)      # some faces barely bedded at all
    return z + k * patchy * band * (np.floor(t) + smoothstep(f, 0.26, 0.74) - t)


def crown_radius(x, y):
    """Radius of the summit plateau in the direction of (x, y): exactly round where the last stair arrives,
    bulging and ragged everywhere else, so the crown reads as a rock and not as a drum."""
    dx = x - PLATEAU_C[0]
    dy = y - PLATEAU_C[1]
    r = np.maximum(np.hypot(dx, dy), 1e-6)
    cx, cy = dx / r, dy / r
    n = 0.5 + 0.5 * fbm(cx * 1.6 + 3.1, cy * 1.6 - 1.7, 2, SEED + 80)
    n = n + 0.45 * fbm(cx * 5.3, cy * 5.3, 2, SEED + 81) + 0.2 * fbm(cx * 14.0, cy * 14.0, 2, SEED + 82)
    away = np.where(dx < 0.0, smoothstep(np.abs(dy), 16.0, 44.0), 1.0)          # clear of the stair and its landing
    return PLATEAU_R + 34.0 * np.clip(n, 0.0, 1.4) * away


# ----------------------------------------------------------------------------- terrain
def height(x, y, detail=True, masks=None):
    """Terrain height at world (x, y). Arrays broadcast. `detail=False` skips sub-10 m noise (far field).

    If `masks` is a dict it is filled with float arrays in [0, 1]: "route" (the paved band)
    and "wall" (the cliff on the mountain side).
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x, y = np.broadcast_arrays(x, y)
    s = SEED

    # organic warp so nothing follows the construction lines exactly
    wx = x + 22.0 * fbm(x / 310.0, y / 310.0, 2, s + 1)
    wy = y + 22.0 * fbm(x / 310.0, y / 310.0, 2, s + 2)

    H = route_z(x)
    w = half_width(x)
    edge_wobble = 2.2 * fbm(x / 23.0, y * 0.0 + 0.37, 2, s + 3)
    tR = np.maximum(y - (w + edge_wobble), 0.0)
    tL = np.maximum(-y - (w - edge_wobble), 0.0)

    # ---- mountain side (+y): talus, then a stratified cliff, then the upper slopes of the massif
    Hw = wall_height(x) * (0.72 + 0.56 * (0.5 + 0.5 * fbm(x / 140.0, y / 500.0, 2, s + 4)))
    Hc = 0.74 * Hw
    cliff_w = np.maximum(Hc / 2.3, 1.0)
    cliff = Hc * smoothstep(tR, 5.0, 5.0 + cliff_w)
    strata = 1.5 * np.sin(2.0 * np.pi * (cliff / 11.0) + 2.5 * fbm(wx / 90.0, wy / 90.0, 2, s + 5))
    cliff = cliff + strata * smoothstep(cliff, 2.0, 9.0) * smoothstep(Hc - cliff, 0.0, 6.0)
    talus = 0.62 * np.minimum(tR, 9.0)
    upper = 0.42 * np.maximum(tR - 5.0 - cliff_w, 0.0)
    upper = 230.0 * (1.0 - np.exp(-upper / 230.0))
    zR = H + talus + cliff + upper
    cap = np.where(x < 1180.0, 668.0, 668.0 + (H - 639.0) * 0.5)
    zR = smin(zR, cap + 0.0 * zR, 14.0)
    zR = zR - 260.0 * smoothstep(y, 900.0, 2600.0)             # the far side of the massif falls away

    # ---- open side (-y): a steep fall into a basin whose floor climbs far more slowly than the route,
    # then secondary ridges beyond it so the view has layers
    basin = -6.0 + 0.22 * np.maximum(H, 0.0)
    D = np.maximum(H - basin, 5.0)
    Ls = np.maximum(D / 1.7, 5.0)
    zL = H - D * (1.0 - np.exp(-tL / Ls)) - 0.05 * tL
    zL = zL + 0.30 * np.maximum(H, 0.0) * smoothstep(tL, 140.0, 520.0) * (1.0 - smoothstep(tL, 900.0, 1700.0)) \
        * ridged(x / 640.0, y / 640.0, 3, s + 15)

    side = smoothstep(y, -1.5, 1.5)
    z = zL + (zR - zL) * side

    # ---- summit: a flat-topped crown with cliffs all round, reached by the last stair
    r = np.hypot(x - PLATEAU_C[0], y - PLATEAU_C[1])
    rr = np.maximum(r - crown_radius(x, y), 0.0)
    zS = PLATEAU_Z - 300.0 * (1.0 - np.exp(-rr / 62.0)) - 0.18 * rr
    # outside the paved terrace the rock shoulders step down unevenly, so the skyline of the crown is not a ruled line
    shoulder = smoothstep(r, PLATEAU_R + 2.0, PLATEAU_R + 15.0) * (1.0 - smoothstep(rr, 0.0, 30.0))
    zS = zS - shoulder * 26.0 * (0.5 + 0.5 * fbm(x / 33.0, y / 33.0, 2, s + 83)) ** 1.5
    causeway = H - 0.95 * np.maximum(np.abs(y) - 11.0, 0.0)
    hmix = np.clip(0.5 + (zS - causeway) / 2.4, 0.0, 1.0)             # smooth maximum that adds almost nothing where the two agree
    zS = np.where(x < 1320.0, causeway + (zS - causeway) * hmix + 1.2 * hmix * (1.0 - hmix), zS)
    wS = smoothstep(x, 1236.0, 1300.0)
    z = z + (zS - z) * wS

    # ---- lowland floor, coast and sea on the open side; distant ranges elsewhere
    floor = -7.5 + 4.5 * fbm(x / 420.0, y / 420.0, 3, s + 6) + 0.012 * np.maximum(x, 0.0)
    coast = -2350.0 + 330.0 * fbm(x / 1500.0, y * 0.0 + 0.11, 2, s + 7)
    coast = coast - 0.25 * np.maximum(x, 0.0)                    # the shore recedes ahead, so the sea stays in view
    floor = floor - 26.0 * smoothstep(-y, -coast - 250.0, -coast + 350.0)
    z = smax(z, floor, 3.5)
    dist = np.hypot(x - 700.0, y - 250.0)
    landward = smoothstep(y + 0.25 * np.maximum(x, 0.0), -2300.0, -700.0)
    far_amp = 560.0 * smoothstep(dist, 2400.0, 6500.0) * landward
    z = z + far_amp * (0.25 + 0.75 * ridged(x / 2300.0, y / 2300.0, 5, s + 8))

    # ---- relief on the flanks; the route band stays smooth
    off = np.where(y >= 0.0, tR, tL)
    on_way = (1.0 - smoothstep(np.abs(y), 9.0, 22.0)) * (1.0 - smoothstep(x, 1300.0, 1312.0))   # the last stair cuts through the crown
    wflank = smoothstep(off, 1.5, 32.0) * (1.0 - wS) + smoothstep(r, PLATEAU_R + 3.0, PLATEAU_R + 14.0) * (1.0 - on_way) * wS
    wrough = smoothstep(off, 0.3, 5.0) * (1.0 - wS * (1.0 - smoothstep(rr, -2.0, 6.0)))
    relief = 40.0 * (ridged(wx / 190.0, wy / 190.0, 4, s + 9) - 0.45)
    relief = relief + 20.0 * (ridged(x / 52.0, wy / 165.0, 3, s + 10) - 0.5)          # gullies running downslope
    relief = relief + 5.5 * (ridged(x / 19.0, wy / 58.0, 3, s + 16) - 0.5)            # rock ribs
    relief = relief + 1.7 * (ridged(wx / 6.5, wy / 14.0, 2, s + 17) - 0.5)
    crag_zone = smoothstep(x, 560.0, 700.0) * (1.0 - smoothstep(x, 1150.0, 1260.0))
    crags = ridged(wx / 41.0, wy / 41.0, 3, s + 11)
    relief = relief + 30.0 * crag_zone * np.maximum(crags - 0.42, 0.0) ** 1.35 * (0.35 + 0.65 * side) * 2.2
    relief = relief * (0.22 + 0.78 * smoothstep(H, 8.0, 115.0))                       # gentle in the foothills
    z = z + relief * wflank
    if detail:
        # strata: cliff bands and ledges on the flanks, fading out towards the edge of the detailed mesh
        tf = wflank * (1.0 - smoothstep(np.abs(y), 650.0, 1050.0)) * smoothstep(x, -420.0, -150.0) * (1.0 - smoothstep(x, 1620.0, 1820.0))
        tf = tf * (0.2 + 0.8 * smoothstep(z, 30.0, 170.0))                         # barely there in the foothills
        z = _terrace(z, x, y, 27.0, 0.60 * tf, s + 70)
        z = _terrace(z, x, y, 8.5, 0.38 * tf * (1.0 - smoothstep(off, 90.0, 260.0)), s + 75)
    if masks is not None:
        masks["route"] = 1.0 - smoothstep(off, 0.0, 1.6)
        masks["wall"] = smoothstep(tR, 3.0, 9.0) * smoothstep(Hc, 6.0, 20.0)
    built = np.maximum(1.0 - smoothstep(off, 0.0, 1.6), wS * (1.0 - smoothstep(r, PLATEAU_R - 2.5, PLATEAU_R - 0.5)))
    z = z - 0.9 * built * paved(x)                                    # built surfaces sit proud of the ground under them
    if detail:
        fade = 1.0 - smoothstep(np.abs(y), 1100.0, 1450.0)
        z = z + fade * wflank * 2.4 * fbm(wx / 15.0, wy / 15.0, 3, s + 12)
        z = z + fade * wrough * 0.42 * fbm(x / 3.3, y / 3.3, 3, s + 13)
        z = z + 0.035 * fbm(x / 1.9, y / 1.9, 2, s + 14)
    return z


# ----------------------------------------------------------------------------- meshes
def near_grid(dx=0.8, d_fine=0.5, band=110.0, growth=1.07, d_max=8.0, half_span=1500.0,
              x0=-700.0, x1=1900.0):
    """Coordinates of the detailed terrain mesh: fine near the route, coarser away from it."""
    xs = np.arange(x0, x1 + 0.5 * dx, dx)
    side = [band]
    step = d_fine
    while side[-1] < half_span:
        step = min(step * growth, d_max)
        side.append(side[-1] + step)
    side = np.array(side[1:])
    centre = np.arange(-band, band + 0.5 * d_fine, d_fine)
    ys = np.concatenate([-side[::-1], centre, side])
    return xs, ys


def far_grid(step=20.0, x0=-7000.0, x1=9000.0, y0=-9000.0, y1=7000.0):
    return np.arange(x0, x1 + 0.5 * step, step), np.arange(y0, y1 + 0.5 * step, step)


# ----------------------------------------------------------------------------- camera
def u_to_mohs(u):
    return 50.0 * u


def camera_state(u):
    """Camera position and aim for progress u (scalar or array). Returns dict of arrays.

    The climb starts on the axis of the forecourt, passes through the middle of the gate, then moves out
    to the open side of the stair and stays there until it settles in front of the summit temple."""
    u = np.clip(np.asarray(u, dtype=np.float64), 0.0, 1.0)
    x = X_CAM0 + u * (X_CAM1 - X_CAM0)
    sway = smoothstep(u, 0.07, 0.16) * (1.0 - smoothstep(u, 0.84, 0.94))
    y = _ctrl_s(u, [(0.0, 0.0), (0.05, 0.0), (0.13, -15.5), (0.30, -15.5), (0.36, -11.5), (0.47, -11.5),
                    (0.53, -14.5), (0.86, -15.0), (0.93, -11.0), (1.0, -5.0)])
    y = y - 1.8 * np.sin(2.0 * np.pi * (2.0 * u + 0.1)) * sway
    clear = _ctrl_s(u, [(0.0, 2.3), (0.012, 2.5), (0.05, 8.5), (0.10, 11.0), (0.30, 11.0), (0.36, 7.0),
                        (0.47, 7.0), (0.52, 10.0), (0.88, 10.5), (0.95, 9.0), (1.0, 5.6)], sigma=0.010)
    blend = smoothstep(u, 0.0, 0.05)                 # start standing on the forecourt, then lift off
    blend = blend * (1.0 - smoothstep(u, 0.895, 0.955))   # and settle back onto the true profile at the top
    z = (route_z(x) * (1.0 - blend) + route_z_cam(x) * blend) + clear
    # yaw is measured from +x, positive towards +y (left, the mountain side)
    yaw = np.radians(_ctrl_s(u, [(0.0, 0.0), (0.05, 0.0), (0.13, -7.0), (0.30, -7.0), (0.36, -3.0), (0.47, -3.0),
                                 (0.52, -7.5), (0.86, -8.0), (0.93, -5.0), (1.0, 4.0)]))
    yaw = yaw + np.radians(2.0) * np.sin(2.0 * np.pi * (2.0 * u + 0.38)) * sway
    pitch = np.radians(_ctrl_s(u, [(0.0, 4.5), (0.05, 6.0), (0.12, 8.0), (0.30, 8.5), (0.48, 7.5), (0.52, 7.0),
                                   (0.70, 8.0), (0.88, 8.0), (0.95, 4.0), (1.0, 2.2)]))
    fx = np.cos(pitch) * np.cos(yaw)
    fy = np.cos(pitch) * np.sin(yaw)
    fz = np.sin(pitch)
    return {"u": u, "pos": np.stack([x, y, z], axis=-1), "fwd": np.stack([fx, fy, fz], axis=-1),
            "yaw": yaw, "pitch": pitch}


def camera_clearance(n=2000):
    """Height of the camera above the terrain directly below it, sampled along the whole path."""
    st = camera_state(np.linspace(0.0, 1.0, n))
    p = st["pos"]
    return p[:, 2] - height(p[:, 0], p[:, 1])
