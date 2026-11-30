"""Everything built: the sacred way (forecourt, gate, stairs, terraces), columns, the summit temple,
the podium and the golden dodecahedron. Marble, stone, gold and bronze materials.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import world as W
from bl_util import Timer, asset, collection, link, load_image, log, mesh_from_arrays, new_material

STAIR_W = 9.0          # width of the stairs
TEMPLE = {"x0": 1372.0, "cols_front": 8, "cols_side": 12, "pitch": 4.3, "y_centre": 8.0, "col_h": 10.4, "col_r": 0.95}
SHRINE_X = (150.0, 285.0, 430.0, 555.0, 700.0, 838.0, 975.0, 1115.0)
SHRINE_OFFSET = 34.0   # how far out on the open slope the shrines stand, beyond the edge of the way
BOUNDS = []            # (name, min xyz, max xyz) of everything solid, for the camera clearance check
_MATS = {}


# ============================================================================== materials
def marble():
    if "marble" in _MATS:
        return _MATS["marble"]
    mat, N = new_material("marble")
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    geo = N.new("ShaderNodeNewGeometry")
    P = geo.outputs["Position"]
    large = N.noise(P, 0.15, 3.0)
    vein = N.noise(P, 1.3, 6.0, 0.7, 1.2)
    fine = N.noise(P, 9.0, 4.0)
    col = N.mix_rgb(N.smoothstep(large, 0.35, 0.70), (0.80, 0.76, 0.69, 1.0), (0.66, 0.62, 0.56, 1.0))
    vline = N.smoothstep(N.math("ABSOLUTE", N.math("SUBTRACT", vein, 0.5)), 0.0, 0.04)
    col = N.mix_rgb(N.math("MULTIPLY", N.math("SUBTRACT", 1.0, vline), 0.35), col, (0.46, 0.43, 0.41, 1.0))
    streak = N.smoothstep(N.noise(N.mapping(P, scale=(1.6, 1.6, 0.12)), 1.0, 4.0), 0.45, 0.75)
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.9
    crease = N.smoothstep(ao.outputs["AO"], 0.25, 0.9)
    shade = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.math("MULTIPLY", streak, 0.22)), N.math("ADD", 0.52, N.math("MULTIPLY", crease, 0.48)))
    col = N.mix_rgb(1.0, col, N.combine_xyz(shade, N.math("MULTIPLY", shade, 0.98), N.math("MULTIPLY", shade, 0.93)), blend="MULTIPLY")
    up = N.smoothstep(N.separate_xyz(geo.outputs["Normal"])[2], 0.6, 0.95)
    col = N.mix_rgb(N.math("MULTIPLY", N.math("MULTIPLY", up, N.smoothstep(large, 0.3, 0.8)), 0.3), col, (0.55, 0.50, 0.36, 1.0))
    stone = N.image(asset("tex", "rock_boulder_dry", "disp.png"), N.mapping(P, scale=(1.0 / 2.2,) * 3), "Non-Color", box=True)
    hgt = N.math("ADD", N.math("MULTIPLY", stone, 0.020), N.math("ADD", N.math("MULTIPLY", fine, 0.006), N.math("MULTIPLY", N.noise(P, 45.0, 3.0), 0.0025)))
    bump = N.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 1.0
    N.link(hgt, bump.inputs["Height"])
    N.link(col, bsdf.inputs["Base Color"])
    N.link(N.math("ADD", 0.50, N.math("MULTIPLY", fine, 0.28)), bsdf.inputs["Roughness"])
    N.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    N.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _MATS["marble"] = mat
    return mat


def paving():
    if "paving" in _MATS:
        return _MATS["paving"]
    mat, N = new_material("paving")
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    P = N.new("ShaderNodeNewGeometry").outputs["Position"]
    vec = N.mapping(P, scale=(1.0 / 3.4,) * 3)
    col = N.image(asset("tex", "white_sandstone_blocks_02", "diff.jpg"), vec, "sRGB", box=True)
    hgt = N.image(asset("tex", "white_sandstone_blocks_02", "disp.png"), vec, "Non-Color", box=True)
    rgh = N.image(asset("tex", "white_sandstone_blocks_02", "rough.jpg"), vec, "Non-Color", box=True)
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.7
    dirt = N.math("ADD", 0.55, N.math("MULTIPLY", N.smoothstep(ao.outputs["AO"], 0.25, 0.9), 0.45))
    tone = N.math("MULTIPLY", dirt, N.math("ADD", 0.86, N.math("MULTIPLY", N.noise(P, 0.11, 3.0), 0.34)))
    col = N.mix_rgb(1.0, col, N.combine_xyz(tone, tone, N.math("MULTIPLY", tone, 0.96)), blend="MULTIPLY")
    bump = N.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.06
    N.link(hgt, bump.inputs["Height"])
    N.link(col, bsdf.inputs["Base Color"])
    N.link(rgh, bsdf.inputs["Roughness"])
    N.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    N.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _MATS["paving"] = mat
    return mat


def metal(name, color, roughness, emission=0.0):
    if name in _MATS:
        return _MATS[name]
    mat, N = new_material(name)
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    P = N.new("ShaderNodeNewGeometry").outputs["Position"]
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = 1.0
    N.link(N.math("ADD", roughness - 0.06, N.math("MULTIPLY", N.noise(P, 14.0, 3.0), 0.12)), bsdf.inputs["Roughness"])
    if emission > 0.0:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.62, 0.22, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    N.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _MATS[name] = mat
    return mat


def gold():
    return metal("gold", (1.0, 0.71, 0.29, 1.0), 0.24)


def patina_bronze():
    """Cast bronze that has stood outdoors for centuries: dark metal, green-grey verdigris where the rain
    runs and collects, and bright worn metal on the edges."""
    if "patina_bronze" in _MATS:
        return _MATS["patina_bronze"]
    mat, N = new_material("patina_bronze")
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    geo = N.new("ShaderNodeNewGeometry")
    P = geo.outputs["Position"]
    big = N.noise(P, 1.3, 4.0, 0.6)
    fine = N.noise(P, 11.0, 4.0, 0.6)
    runs = N.noise(N.mapping(P, scale=(3.2, 3.2, 0.3)), 1.0, 3.0)                 # streaks running down the faces
    up = N.smoothstep(N.separate_xyz(geo.outputs["Normal"])[2], -0.3, 0.9)
    edge = N.smoothstep(geo.outputs["Pointiness"], 0.515, 0.58)
    pat = N.math("ADD", N.math("ADD", N.math("MULTIPLY", big, 0.70), N.math("MULTIPLY", runs, 0.42)), N.math("MULTIPLY", up, 0.26))
    pat = N.math("MULTIPLY", N.smoothstep(pat, 0.56, 0.80), N.math("SUBTRACT", 1.0, N.math("MULTIPLY", edge, 0.85)))
    col = N.mix_rgb(N.math("MULTIPLY", edge, 0.8), (0.19, 0.115, 0.055, 1.0), (0.72, 0.50, 0.23, 1.0))
    col = N.mix_rgb(pat, col, N.mix_rgb(fine, (0.17, 0.33, 0.28, 1.0), (0.30, 0.47, 0.40, 1.0)))
    N.link(col, bsdf.inputs["Base Color"])
    N.link(N.math("SUBTRACT", 1.0, N.math("MULTIPLY", pat, 0.92)), bsdf.inputs["Metallic"])
    rough = N.mix_f(edge, N.math("ADD", 0.40, N.math("MULTIPLY", fine, 0.16)), 0.27)
    N.link(N.mix_f(pat, rough, 0.9), bsdf.inputs["Roughness"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 1.0
    N.link(N.math("ADD", N.math("MULTIPLY", fine, 0.004), N.math("ADD", N.math("MULTIPLY", N.noise(P, 30.0, 2.0), 0.002), N.math("MULTIPLY", pat, 0.003))),
           bump.inputs["Height"])
    N.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    N.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _MATS["patina_bronze"] = mat
    return mat


# ============================================================================== geometry helpers
class Blocks:
    """Collects boxes and other six-sided blocks into one mesh; one bevel modifier softens every edge."""

    def __init__(self):
        self.v = []
        self.f = []

    def hexa(self, p):
        """p: 8 points, bottom ring counter-clockwise seen from above, then the top ring in the same order."""
        i = len(self.v)
        self.v.extend(p)
        self.f += [[i, i + 3, i + 2, i + 1], [i + 4, i + 5, i + 6, i + 7], [i, i + 1, i + 5, i + 4],
                   [i + 1, i + 2, i + 6, i + 5], [i + 2, i + 3, i + 7, i + 6], [i + 3, i, i + 4, i + 7]]

    def box(self, x0, x1, y0, y1, z0, z1):
        self.hexa([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                   (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])

    def build(self, name, mat, coll, bevel=0.03, track=True):
        if not self.v:
            return None
        v = np.array(self.v, dtype=np.float64)
        obj = link(bpy.data.objects.new(name, mesh_from_arrays(name, v, np.array(self.f), smooth=False)), coll)
        obj.data.materials.append(mat)
        if bevel:
            m = obj.modifiers.new("bevel", "BEVEL")
            m.width = bevel
            m.segments = 2
            m.limit_method = "ANGLE"
        if track:                                                      # one bound per block, not one for the lot
            for i in range(0, len(v), 8):
                BOUNDS.append((name, v[i:i + 8].min(axis=0), v[i:i + 8].max(axis=0)))
        return obj


def poly_mesh(name, verts, faces, mat, coll, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [list(map(int, f)) for f in faces])
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    obj = link(bpy.data.objects.new(name, me), coll)
    me.materials.append(mat)
    return obj


def column_mesh(name, height, r0, r1, flutes=20, per_flute=6, rings=22, capital=True, broken_seed=None):
    """Doric column standing on z=0: fluted shaft with entasis, then echinus and abacus."""
    na = flutes * per_flute
    k = np.arange(na)
    theta = k / na * 2.0 * math.pi
    flute = np.sin(math.pi * (k % per_flute) / per_flute)             # 0 on the sharp arris, 1 mid-flute
    cap_h = (0.55 * r1 + 0.42 * r1) if capital else 0.0
    hs = height - cap_h
    zs = list(np.linspace(0.0, hs, rings))
    prof = []                                                          # (z, radius, flute depth)
    for z in zs:
        t = z / hs
        r = r0 - (r0 - r1) * t ** 1.7
        fade = 1.0 if not capital else float(W.smoothstep(hs - z, 0.0, 0.25 * r1))
        prof.append((z, r, 0.05 * fade))
    if capital:
        for t in (0.25, 0.5, 0.75, 1.0):                               # echinus: a cushion flaring to the abacus
            prof.append((hs + 0.55 * r1 * t, r1 * (1.0 + 0.42 * math.sin(t * math.pi / 2) ** 0.8), 0.0))
    rng = np.random.default_rng(broken_seed if broken_seed is not None else 0)
    verts = []
    for j, (z, r, fd) in enumerate(prof):
        rr = r * (1.0 - fd * flute)
        zz = np.full(na, z)
        if broken_seed is not None and j == len(prof) - 1:             # ragged break
            zz = z + 0.35 * np.interp(k, np.linspace(0, na, 9), np.append(rng.uniform(-1, 1, 8), 0.0))
            zz[-1] = zz[0]
        verts.append(np.stack([rr * np.cos(theta), rr * np.sin(theta), zz], axis=-1))
    verts = np.concatenate(verts)
    nr = len(prof)
    idx = np.arange(nr * na).reshape(nr, na)
    a, b = idx[:-1, :], idx[1:, :]
    faces = np.stack([a, np.roll(a, -1, axis=1), np.roll(b, -1, axis=1), b], axis=-1).reshape(-1, 4)
    extra_v, extra_f = [], []
    base = len(verts)
    if capital:                                                        # abacus: a square slab
        s, z0, z1 = 1.42 * r1 * 1.0, hs + 0.55 * r1, height
        pts = [(-s, -s, z0), (s, -s, z0), (s, s, z0), (-s, s, z0), (-s, -s, z1), (s, -s, z1), (s, s, z1), (-s, s, z1)]
        extra_v += pts
        i = base
        extra_f += [[i, i + 3, i + 2, i + 1], [i + 4, i + 5, i + 6, i + 7], [i, i + 1, i + 5, i + 4],
                    [i + 1, i + 2, i + 6, i + 5], [i + 2, i + 3, i + 7, i + 6], [i + 3, i, i + 4, i + 7]]
    else:                                                              # cap the top with a fan
        top = verts[idx[-1]]
        c = base
        extra_v.append((0.0, 0.0, float(top[:, 2].mean()) + (0.12 if broken_seed is not None else 0.0)))
    me = bpy.data.meshes.new(name)
    allv = [tuple(map(float, v)) for v in verts] + [tuple(map(float, v)) for v in extra_v]
    allf = [list(map(int, f)) for f in faces] + extra_f
    if not capital:
        ring = idx[-1]
        allf += [[int(ring[i]), int(ring[(i + 1) % na]), c] for i in range(na)]
    me.from_pydata(allv, [], allf)
    me.update()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    try:
        me.set_sharp_from_angle(angle=math.radians(32.0))
    except Exception as e:  # noqa: BLE001
        log("WARN set_sharp_from_angle: %r" % (e,))
    me.materials.append(marble())
    obj = link(bpy.data.objects.new(name, me), collection("protos"))
    obj.hide_render = True
    obj.hide_viewport = True
    obj["height"] = height
    obj["radius"] = max(r0, 1.42 * r1 if capital else r0)
    return obj


def put(proto, x, y, z, yaw=0.0, coll=None, name=None):
    o = proto.copy()
    o.hide_render = False
    o.hide_viewport = False
    o.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z")
    (coll or collection("built")).objects.link(o)
    r, h = float(proto["radius"]), float(proto["height"])
    BOUNDS.append((name or proto.name, np.array([x - r, y - r, z]), np.array([x + r, y + r, z + h])))
    return o


# ============================================================================== the sacred way
def stair_flight(blocks, sides, x0, x1, z0, z1, riser, width=STAIR_W):
    n = max(1, int(round((z1 - z0) / riser)))
    tread = (x1 - x0) / n
    rise = (z1 - z0) / n
    for i in range(n):
        xa = x0 + i * tread
        blocks.box(xa, xa + tread + 0.3, -width / 2, width / 2, z0 + i * rise - 3.2, z0 + (i + 1) * rise)
    slope = (z1 - z0) / (x1 - x0)

    def nose(x):                                                       # the line through the front edges of the steps
        return z0 + rise + (x - x0) * slope

    for sgn in (-1.0, 1.0):                                            # a parapet that climbs with the stair, in 4 m lengths
        ya, yb = sorted((sgn * width / 2, sgn * (width / 2 + 0.62)))
        m = max(1, int(round((x1 - x0) / 4.0)))
        for i in range(m):
            xa, xb = x0 + (x1 - x0) * i / m, x0 + (x1 - x0) * (i + 1) / m
            za, zb = nose(xa), nose(xb)
            sides.hexa([(xa, ya, za - 3.6), (xb, ya, zb - 3.6), (xb, yb, zb - 3.6), (xa, yb, za - 3.6),
                        (xa, ya, za + 0.78), (xb, ya, zb + 0.78), (xb, yb, zb + 0.78), (xa, yb, za + 0.78)])
            sides.hexa([(xa, ya - 0.07, za + 0.78), (xb, ya - 0.07, zb + 0.78), (xb, yb + 0.07, zb + 0.78), (xa, yb + 0.07, za + 0.78),
                        (xa, ya - 0.07, za + 0.94), (xb, ya - 0.07, zb + 0.94), (xb, yb + 0.07, zb + 0.94), (xa, yb + 0.07, za + 0.94)])
        k = max(1, int(round((x1 - x0) / 13.0)))                       # piers with a low pyramid cap
        yc = sgn * (width / 2 + 0.31)
        for i in range(k + 1):
            xp = x0 + (x1 - x0) * i / k
            zp = nose(xp) if 0 < i < k else (z0 if i == 0 else z1)
            sides.box(xp - 0.5, xp + 0.5, yc - 0.5, yc + 0.5, zp - 3.6, zp + 1.5)
            sides.box(xp - 0.6, xp + 0.6, yc - 0.6, yc + 0.6, zp + 1.5, zp + 1.66)
            sides.hexa([(xp - 0.52, yc - 0.52, zp + 1.66), (xp + 0.52, yc - 0.52, zp + 1.66), (xp + 0.52, yc + 0.52, zp + 1.66), (xp - 0.52, yc + 0.52, zp + 1.66),
                        (xp - 0.06, yc - 0.06, zp + 2.0), (xp + 0.06, yc - 0.06, zp + 2.0), (xp + 0.06, yc + 0.06, zp + 2.0), (xp - 0.06, yc + 0.06, zp + 2.0)])
    return n


def build_way():
    coll = collection("built")
    steps, sides, slabs = Blocks(), Blocks(), Blocks()
    slabs.box(-74.0, -1.8, -25.5, 25.5, -3.5, 0.0)                     # forecourt
    for sgn in (-1.0, 1.0):                                            # a low wall with piers down each side of it
        y = sgn * 25.0
        sides.box(-74.0, -4.0, y - 0.3, y + 0.3, -0.5, 0.85)
        sides.box(-74.0, -4.0, y - 0.38, y + 0.38, 0.85, 1.0)
        for xp in np.linspace(-73.4, -4.6, 8):
            sides.box(xp - 0.55, xp + 0.55, y - 0.55, y + 0.55, -0.5, 1.5)
            sides.box(xp - 0.66, xp + 0.66, y - 0.66, y + 0.66, 1.5, 1.68)
    n_steps = 0
    for s in W.SEGMENTS:
        x0, x1, z0, z1 = s["x0"], s["x1"], s["z0"], s["z1"]
        if s["kind"] == "ramp":
            n_steps += stair_flight(steps, sides, x0, x1, z0, z1, 0.16)
        elif s["kind"] == "stair":
            n_steps += stair_flight(steps, sides, x0, x1, z0, z1, 0.30)
        elif s["kind"] == "path":                                      # narrower, older flights higher up
            n_steps += stair_flight(steps, sides, x0, x1, z0, z1, 0.30, width=5.0)
        elif s["kind"] == "flat" and x1 < 1295.0:
            hw = float(W.half_width(0.5 * (x0 + x1))) - 0.6
            slabs.box(x0 - 0.3, x1 + 0.3, -hw, hw, z0 - 3.5, z0)
    slabs.box(1289.5, 1316.0, -11.5, 11.5, PLATEAU - 3.0, PLATEAU)     # head of the last stair
    v, f = lathe([(0.0, PLATEAU - 3.0), (W.PLATEAU_R - 3.0, PLATEAU - 3.0), (W.PLATEAU_R - 3.0, PLATEAU), (0.0, PLATEAU)], 48)
    disc = poly_mesh("summit_terrace", v, f, paving(), coll)           # round terrace that fits the summit crown
    disc.location = (W.PLATEAU_C[0], W.PLATEAU_C[1], 0.0)
    steps.build("way_steps", marble(), coll, bevel=0.018, track=False)
    sides.build("way_sides", marble(), coll, bevel=0.03, track=False)
    slabs.build("way_slabs", paving(), coll, bevel=0.04, track=False)
    log("way: %d steps" % n_steps)


PLATEAU = W.PLATEAU_Z


def entablature(blocks, trig, x0, x1, y0, y1, z, arch_h, frieze_h, corn_h, along="y"):
    """Architrave, frieze with triglyphs, cornice, on a rectangle footprint; returns the top z."""
    blocks.box(x0, x1, y0, y1, z, z + arch_h)
    blocks.box(x0 + 0.03, x1 - 0.03, y0 + 0.03, y1 - 0.03, z + arch_h, z + arch_h + frieze_h)
    zt = z + arch_h
    step = 2.6 * arch_h
    tw = 0.5 * arch_h
    for a in np.arange(y0 + 0.4, y1 - 0.4 + 1e-6, step):                # triglyphs on the two faces across x
        for xf, d in ((x0, -0.07), (x1, 0.07)):
            trig.box(min(xf, xf + d), max(xf, xf + d), a - tw / 2, a + tw / 2, zt + 0.04, zt + frieze_h - 0.02)
    for a in np.arange(x0 + 0.4, x1 - 0.4 + 1e-6, step):                # and on the two faces across y
        for yf, d in ((y0, -0.07), (y1, 0.07)):
            trig.box(a - tw / 2, a + tw / 2, min(yf, yf + d), max(yf, yf + d), zt + 0.04, zt + frieze_h - 0.02)
    o = 0.45 * arch_h
    blocks.box(x0 - o, x1 + o, y0 - o, y1 + o, zt + frieze_h, zt + frieze_h + corn_h)
    return zt + frieze_h + corn_h


def pediment(name, xf, y0, y1, z, rise, depth, coll):
    """Triangular gable whose face is at x = xf, extending `depth` in +x."""
    ym = 0.5 * (y0 + y1)
    v = [(xf, y0, z), (xf, y1, z), (xf, ym, z + rise), (xf + depth, y0, z), (xf + depth, y1, z), (xf + depth, ym, z + rise)]
    f = [[0, 2, 1], [3, 4, 5], [0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]]
    o = poly_mesh(name, v, f, marble(), coll)
    m = o.modifiers.new("bevel", "BEVEL")
    m.width = 0.04
    m.segments = 2
    BOUNDS.append((name, np.array([xf, y0, z]), np.array([xf + depth, y1, z + rise])))
    return o


def text_object(name, body, size, mat, loc, rot_z, coll, extrude=0.03):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(asset("fonts", "GFSDidot-Regular.ttf"), check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.materials.append(mat)
    o = link(bpy.data.objects.new(name, cu), coll)
    # text is written in the object's XY plane; stand it up and turn it to face the viewer
    o.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
    return o


def build_gate():
    coll = collection("built")
    col = column_mesh("col_gate", 10.6, 0.80, 0.64, rings=28)
    b, t = Blocks(), Blocks()
    b.box(-3.2, 3.2, -12.2, 12.2, -3.0, 0.30)
    b.box(-2.6, 2.6, -11.6, 11.6, 0.30, 0.60)
    ys = (-9.3, -3.1, 3.1, 9.3)
    for y in ys:
        put(col, 0.0, y, 0.60, coll=coll, name="gate_col")
    arch_z = 0.60 + 10.6
    top = entablature(b, t, -1.2, 1.2, -10.5, 10.5, arch_z, 1.20, 1.15, 0.50)
    b.build("gate_blocks", marble(), coll, bevel=0.035)
    t.build("gate_triglyphs", marble(), coll, bevel=0.012, track=False)
    pediment("gate_pediment", -1.2 - 0.35, -11.1, 11.1, top, 3.0, 3.1, coll)
    # "Let no one ignorant of geometry enter" (the motto over the door of Plato's Academy), facing the visitor.
    # A text object reads along its local +x; rotating by -90 degrees about z makes that -y and its face -x.
    text_object("gate_inscription", "\u0391\u0393\u0395\u03a9\u039c\u0395\u03a4\u03a1\u0397\u03a4\u039f\u03a3 \u039c\u0397\u0394\u0395\u0399\u03a3 \u0395\u0399\u03a3\u0399\u03a4\u03a9",
                0.74, gold(), (-1.225, 0.0, arch_z + 0.60), -math.pi / 2, coll)
    log("gate built, top %.1f m" % (top + 3.0))


def build_terraces():
    """Columns flanking the landings: the mountain side keeps its beam, the open side is in ruins."""
    coll = collection("built")
    rng = np.random.default_rng(W.SEED + 300)
    col = column_mesh("col_way", 7.6, 0.56, 0.45)
    stumps = [column_mesh("col_stump_%d" % i, h, 0.56, 0.56 - 0.11 * h / 7.6, capital=False, broken_seed=10 + i)
              for i, h in enumerate((1.4, 2.6, 4.3))]
    b, t = Blocks(), Blocks()
    count = 0
    for s in W.SEGMENTS:
        x0, x1, z0 = s["x0"], s["x1"], s["z0"]
        if s["kind"] != "flat" or x1 > 1295.0:
            continue
        hw = float(W.half_width(0.5 * (x0 + x1))) - 2.0
        n = max(2, int((x1 - x0 - 3.0) // 4.2) + 1)
        xs = np.linspace(x0 + 1.8, x1 - 1.8, n)
        b.box(x0 + 0.6, x1 - 0.6, hw - 1.0, hw + 1.0, z0, z0 + 0.32)        # plinth courses
        b.box(x0 + 0.6, x1 - 0.6, -hw - 1.0, -hw + 1.0, z0, z0 + 0.32)
        for x in xs:
            put(col, x, hw, z0 + 0.32, coll=coll, name="way_col")
            count += 1
        entablature(b, t, xs[0] - 0.8, xs[-1] + 0.8, hw - 0.8, hw + 0.8, z0 + 0.32 + 7.6, 0.8, 0.75, 0.32)
        for x in xs:                                                          # open side: mostly broken
            r = rng.random()
            if r < 0.3:
                put(col, x, -hw, z0 + 0.32, coll=coll, name="way_col")
            elif r < 0.85:
                put(stumps[int(rng.integers(3))], x, -hw, z0 + 0.32, yaw=rng.uniform(0, 6.28), coll=coll, name="way_stump")
            count += 1
    b.build("terrace_blocks", marble(), coll, bevel=0.03)
    t.build("terrace_triglyphs", marble(), coll, bevel=0.012, track=False)
    log("terraces: %d columns" % count)


def dodecahedron(radius):
    phi = (1.0 + 5.0 ** 0.5) / 2.0
    v = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    for a in (-1, 1):
        for bb in (-1, 1):
            v += [(0.0, a / phi, bb * phi), (a / phi, bb * phi, 0.0), (a * phi, 0.0, bb / phi)]
    v = np.array(v, dtype=np.float64)
    v *= radius / np.linalg.norm(v[0])
    # the 12 faces are the pentagons nearest each icosahedral axis
    axes = []
    for a in (-1, 1):
        for bb in (-1, 1):
            axes += [(0.0, a * phi, bb * 1.0), (a * 1.0, 0.0, bb * phi), (a * phi, bb * 1.0, 0.0)]
    faces = []
    for ax in axes:
        ax = np.array(ax) / np.linalg.norm(ax)
        d = v @ ax
        idx = np.argsort(-d)[:5]
        c = v[idx].mean(axis=0)
        e1 = v[idx[0]] - c
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(ax, e1)
        ang = np.arctan2((v[idx] - c) @ e2, (v[idx] - c) @ e1)
        faces.append([int(i) for i in idx[np.argsort(ang)]])
    return v, faces


def build_summit():
    coll = collection("built")
    T = TEMPLE
    z = PLATEAU
    col = column_mesh("col_temple", T["col_h"], T["col_r"], T["col_r"] * 0.80, flutes=20, rings=30)
    nf, ns, p = T["cols_front"], T["cols_side"], T["pitch"]
    y0 = T["y_centre"] - 0.5 * (nf - 1) * p
    x0 = T["x0"] + 2.2
    ys = [y0 + i * p for i in range(nf)]
    xs = [x0 + i * p for i in range(ns)]
    b, t = Blocks(), Blocks()
    for i, (m, h) in enumerate(((2.9, 0.45), (2.3, 0.90), (1.7, 1.35))):          # three-step platform
        b.box(xs[0] - m, xs[-1] + m, ys[0] - m, ys[-1] + m, z - 0.5, z + h)
    base = z + 1.35
    n = 0
    for x in xs:
        for y in ys:
            if x in (xs[0], xs[-1]) or y in (ys[0], ys[-1]):
                put(col, x, y, base, coll=coll, name="temple_col")
                n += 1
    top = entablature(b, t, xs[0] - 1.25, xs[-1] + 1.25, ys[0] - 1.25, ys[-1] + 1.25, base + T["col_h"], 1.30, 1.30, 0.55)
    # cella: the inner hall, open towards the arriving visitor
    cx0, cx1, cy0, cy1 = xs[1] + 1.0, xs[-2] - 1.0, ys[1] + 0.4, ys[-2] - 0.4
    wall = 0.9
    b.box(cx0, cx1, cy0, cy0 + wall, base, base + T["col_h"])
    b.box(cx0, cx1, cy1 - wall, cy1, base, base + T["col_h"])
    b.box(cx1 - wall, cx1, cy0, cy1, base, base + T["col_h"])
    door = 2.6
    ym = 0.5 * (cy0 + cy1)
    b.box(cx0, cx0 + wall, cy0, ym - door, base, base + T["col_h"])
    b.box(cx0, cx0 + wall, ym + door, cy1, base, base + T["col_h"])
    b.box(cx0, cx0 + wall, ym - door, ym + door, base + 7.6, base + T["col_h"])
    b.box(xs[0] - 1.0, xs[-1] + 1.0, ys[0] - 1.0, ys[-1] + 1.0, top - 0.2, top)        # ceiling
    b.build("temple_blocks", marble(), coll, bevel=0.04)
    t.build("temple_triglyphs", marble(), coll, bevel=0.015, track=False)
    rise = 0.26 * 0.5 * (ys[-1] - ys[0] + 3.4)
    pediment("temple_pediment_front", xs[0] - 1.7, ys[0] - 1.7, ys[-1] + 1.7, top, rise, 1.6, coll)
    pediment("temple_pediment_back", xs[-1] + 0.1, ys[0] - 1.7, ys[-1] + 1.7, top, rise, 1.6, coll)
    ymid = 0.5 * (ys[0] + ys[-1])
    half = 0.5 * (ys[-1] - ys[0]) + 1.7
    roof = [(xs[0] - 1.7, ymid - half, top), (xs[-1] + 1.7, ymid - half, top), (xs[-1] + 1.7, ymid, top + rise), (xs[0] - 1.7, ymid, top + rise),
            (xs[0] - 1.7, ymid + half, top), (xs[-1] + 1.7, ymid + half, top)]
    poly_mesh("temple_roof", roof, [[0, 1, 2, 3], [3, 2, 5, 4]], marble(), coll)
    # warm light inside, spilling out between the columns
    light = bpy.data.lights.new("temple_light", "POINT")
    light.energy = 60000.0
    light.color = (1.0, 0.62, 0.30)
    light.shadow_soft_size = 1.2
    lo = link(bpy.data.objects.new("temple_light", light), coll)
    lo.location = (0.5 * (cx0 + cx1) - 6.0, ym, base + 5.0)
    # podium, facing the visitor
    pod = Blocks()
    px, py = 1347.0, -14.0
    for dy, h in ((0.0, 1.30), (1.75, 0.95), (-1.75, 0.65)):
        pod.box(px - 0.85, px + 0.85, py + dy - 0.85, py + dy + 0.85, z - 0.3, z + h)
    pod.build("podium", marble(), coll, bevel=0.03)
    for dy, h, digit in ((0.0, 1.30, "1"), (1.75, 0.95, "2"), (-1.75, 0.65, "3")):
        text_object("podium_%s" % digit, digit, 0.62, gold(), (px - 0.87, py + dy, z + h * 0.52), -math.pi / 2, coll, extrude=0.02)
    # the golden dodecahedron floating above the podium
    v, f = dodecahedron(1.25)
    d = poly_mesh("dodecahedron", v, f, metal("gold_glow", (1.0, 0.71, 0.29, 1.0), 0.2, emission=0.5), coll)
    d.matrix_world = Matrix.Translation((px, py, z + 5.4)) @ Matrix.Rotation(0.5, 4, "X") @ Matrix.Rotation(0.3, 4, "Y")
    bev = d.modifiers.new("bevel", "BEVEL")
    bev.width = 0.03
    bev.segments = 2
    gl = bpy.data.lights.new("dodecahedron_light", "POINT")
    gl.energy = 15000.0
    gl.color = (1.0, 0.70, 0.32)
    gl.shadow_soft_size = 1.3
    link(bpy.data.objects.new("dodecahedron_light", gl), coll).location = (px, py, z + 5.4)
    BOUNDS.append(("dodecahedron", np.array([px - 1.3, py - 1.3, z + 4.1]), np.array([px + 1.3, py + 1.3, z + 6.7])))
    # the Euler line figure set into the terrace floor in gold, between the stair and the temple
    gold_diagram("summit_figure", "euler", 9.0, Matrix.Translation((1348.0, 3.0, z - 0.04)), coll,
                 mat=metal("gold_inlay", (1.0, 0.71, 0.29, 1.0), 0.22, emission=0.3))
    # a ring of columns round the back of the terrace, part fallen, so the temple does not stand alone against the sky
    rng = np.random.default_rng(W.SEED + 310)
    ring_col = column_mesh("col_ring", 9.0, 0.64, 0.52, rings=26)
    ring_stumps = [column_mesh("col_ring_stump_%d" % i, h, 0.64, 0.64 - 0.12 * h / 9.0, capital=False, broken_seed=40 + i)
                   for i, h in enumerate((1.8, 3.4, 5.6))]
    rb = Blocks()
    cx, cy, rad = W.PLATEAU_C[0], W.PLATEAU_C[1], 76.0
    for a0, a1 in ((24.0, 84.0), (-84.0, -24.0)):
        angles = np.radians(np.arange(a0, a1 + 0.01, 5.0))
        pts = [(cx + rad * math.cos(a), cy + rad * math.sin(a)) for a in angles]
        state = []
        for (x, y) in pts:
            r = rng.random()
            rb.box(x - 0.95, x + 0.95, y - 0.95, y + 0.95, z - 0.4, z + 0.32)
            if r < 0.70:
                put(ring_col, x, y, z + 0.32, coll=coll, name="ring_col")
                state.append(True)
            else:
                state.append(False)
                if r < 0.93:
                    put(ring_stumps[int(rng.integers(3))], x, y, z + 0.32, yaw=rng.uniform(0, 6.28), coll=coll, name="ring_stump")
        for (p, q, okp, okq) in zip(pts[:-1], pts[1:], state[:-1], state[1:]):
            if okp and okq:                                            # a beam from column to column
                d = np.array(q) - np.array(p)
                d /= np.linalg.norm(d)
                nrm = np.array([-d[1], d[0]])
                pa, pb = np.array(p) - 0.7 * d, np.array(q) + 0.7 * d
                for hw, zb0, zb1 in ((0.62, 9.32, 10.12), (0.59, 10.12, 10.86), (0.86, 10.86, 11.16)):
                    ring = [pa - hw * nrm, pb - hw * nrm, pb + hw * nrm, pa + hw * nrm]
                    rb.hexa([(float(c[0]), float(c[1]), z + zb0) for c in ring] + [(float(c[0]), float(c[1]), z + zb1) for c in ring])
    rb.build("ring_blocks", marble(), coll, bevel=0.035)
    log("summit: temple with %d columns, top of pediment %.1f m above the terrace" % (n, top + rise - z))


def check_camera(min_gap=1.2):
    """The camera must never come closer than `min_gap` to anything built. Raises if it does."""
    cam = W.camera_state(np.linspace(0.0, 1.0, 4000))["pos"]
    worst = (1e9, None)
    for name, lo, hi in BOUNDS:
        d = np.maximum(np.maximum(lo[None, :] - cam, cam - hi[None, :]), 0.0)
        gap = float(np.min(np.linalg.norm(d, axis=1)))
        if gap < worst[0]:
            worst = (gap, name)
    log("camera: nearest built object is %s at %.2f m" % (worst[1], worst[0]))
    if worst[0] < min_gap:
        raise RuntimeError("camera path passes %.2f m from %s" % worst)
    return worst[0]


def build_props():
    with Timer("built: way"):
        build_way()
    with Timer("built: gate"):
        build_gate()
    with Timer("built: terraces"):
        build_terraces()
    with Timer("built: summit"):
        build_summit()
    with Timer("built: details"):
        build_details()
    with Timer("built: shrines"):
        build_shrines()
    return check_camera()


# ============================================================================== details
def _outward(v, faces):
    out = []
    for f in faces:
        p = v[list(f)]
        n = np.cross(p[1] - p[0], p[2] - p[1])
        out.append(list(f) if float(n @ p.mean(axis=0)) > 0 else list(f)[::-1])
    return out


def platonic(kind, radius):
    phi = (1.0 + 5.0 ** 0.5) / 2.0
    if kind == "dodecahedron":
        return dodecahedron(radius)
    if kind == "tetrahedron":
        v = np.array([(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)], dtype=np.float64)
        f = [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)]
    elif kind == "cube":
        v = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=np.float64)
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    elif kind == "octahedron":
        v = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], dtype=np.float64)
        f = [(a, b, c) for a in (0, 1) for b in (2, 3) for c in (4, 5)]
    elif kind == "icosahedron":
        v = []
        for a in (-1, 1):
            for b in (-1, 1):
                v += [(0.0, a, b * phi), (a, b * phi, 0.0), (a * phi, 0.0, b)]
        v = np.array(v, dtype=np.float64)
        n = len(v)
        near = lambda i, j: abs(np.linalg.norm(v[i] - v[j]) - 2.0) < 1e-6
        f = [(i, j, k) for i in range(n) for j in range(i + 1, n) for k in range(j + 1, n) if near(i, j) and near(j, k) and near(i, k)]
    else:
        raise ValueError(kind)
    v = v * (radius / np.linalg.norm(v[0]))
    return v, _outward(v, f)


def lathe(profile, segs=28):
    """Surface of revolution about z from (radius, z) points; a radius of 0 closes the end with a fan."""
    verts, faces, rings = [], [], []
    for r, z in profile:
        if r <= 1e-9:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            rings.append(list(range(len(verts), len(verts) + segs)))
            verts += [(r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs), z) for k in range(segs)]
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(segs):
            k2 = (k + 1) % segs
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                faces.append([a[0], b[k2], b[k]])
            elif len(b) == 1:
                faces.append([a[k], a[k2], b[0]])
            else:
                faces.append([a[k], a[k2], b[k2], b[k]])
    return verts, faces


def bronze():
    return metal("bronze", (0.42, 0.25, 0.12, 1.0), 0.42)


def flame_material():
    if "flame" in _MATS:
        return _MATS["flame"]
    mat, N = new_material("flame")
    out = N.new("ShaderNodeOutputMaterial")
    dens = N.new("ShaderNodeVolumeInfo").outputs["Density"]
    bb = N.new("ShaderNodeBlackbody")
    N.link(N.math("ADD", 1250.0, N.math("MULTIPLY", dens, 1500.0)), bb.inputs["Temperature"])
    em = N.new("ShaderNodeEmission")
    N.link(bb.outputs["Color"], em.inputs["Color"])
    N.link(N.math("MULTIPLY", N.math("POWER", dens, 2.1), N.value(110.0, "flame_gain")), em.inputs["Strength"])
    N.link(em.outputs["Emission"], out.inputs["Volume"])
    _MATS["flame"] = mat
    return mat


_BRAZIER = {}


def brazier(x, y, z, coll, power=2600.0):
    """Bronze bowl on a stem with a volumetric flame and the light it throws."""
    if not _BRAZIER:
        v, f = lathe([(0.0, 0.0), (0.36, 0.0), (0.36, 0.05), (0.13, 0.11), (0.075, 0.22), (0.075, 0.98), (0.15, 1.05),
                      (0.52, 1.22), (0.58, 1.34), (0.53, 1.35), (0.40, 1.26), (0.0, 1.24)])
        bowl = poly_mesh("brazier", v, f, bronze(), collection("protos"), smooth=True)
        bowl.hide_render = True
        bowl.hide_viewport = True
        _BRAZIER["bowl"] = bowl
        prof = [(0.0, 1.22)] + [(0.40 * (4 * t * (1 - t)) ** 0.75 * (1 - 0.3 * t), 1.22 + 1.5 * t) for t in np.linspace(0.06, 0.94, 12)] + [(0.0, 2.72)]
        v, f = lathe(prof, 20)
        _BRAZIER["flame_mesh"] = poly_mesh("flame_shape", v, f, bronze(), collection("protos"), smooth=True).data
        tex = bpy.data.textures.new("flame_wisps", "CLOUDS")
        tex.noise_scale = 0.32
        tex.noise_depth = 2
        tex.cloud_type = "COLOR"
        _BRAZIER["tex"] = tex
        bpy.data.objects.remove(bpy.data.objects["flame_shape"])
        _BRAZIER["n"] = 0
    _BRAZIER["n"] += 1
    k = _BRAZIER["n"]
    m = Matrix.Translation((x, y, z))
    o = _BRAZIER["bowl"].copy()
    o.hide_render = False
    o.hide_viewport = False
    o.matrix_world = m
    coll.objects.link(o)
    shape = link(bpy.data.objects.new("flame_shape_%d" % k, _BRAZIER["flame_mesh"]), coll)
    shape.matrix_world = m
    shape.hide_render = True
    vol = link(bpy.data.objects.new("flame_%d" % k, bpy.data.volumes.new("flame_%d" % k)), coll)
    mod = vol.modifiers.new("from_mesh", "MESH_TO_VOLUME")
    mod.object = shape
    mod.resolution_mode = "VOXEL_SIZE"
    mod.voxel_size = 0.045
    mod.interior_band_width = 0.30
    mod.density = 1.0
    d = vol.modifiers.new("wisps", "VOLUME_DISPLACE")
    d.texture = _BRAZIER["tex"]
    d.texture_map_mode = "GLOBAL"
    d.strength = 0.26
    vol.data.materials.append(flame_material())
    light = bpy.data.lights.new("fire_%d" % k, "POINT")
    light.energy = power
    light.color = (1.0, 0.50, 0.17)
    light.shadow_soft_size = 0.28
    link(bpy.data.objects.new("fire_%d" % k, light), coll).location = (x, y, z + 1.9)
    BOUNDS.append(("brazier", np.array([x - 0.6, y - 0.6, z]), np.array([x + 0.6, y + 0.6, z + 2.9])))


def gold_diagram(name, kind, size, matrix, coll, mat=None):
    """A geometric figure in gold wire, drawn in its local XY plane."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.011 * size
    cu.bevel_resolution = 2
    cu.materials.append(mat or gold())

    def line(pts, closed=False):
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        flat = []
        for p in pts:
            flat += [float(p[0]) * size, float(p[1]) * size, 0.0, 1.0]
        sp.points.foreach_set("co", flat)
        sp.use_cyclic_u = closed

    def circle(c, r, n=96):
        a = np.arange(n) / n * 2 * math.pi
        line(np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], axis=-1), closed=True)

    if kind == "euler":                                   # triangle, circumcircle, altitudes, nine-point circle, Euler line
        A, B, C = np.array([-0.62, -0.50]), np.array([0.78, -0.50]), np.array([0.30, 0.74])
        d = 2 * (A[0] * (B[1] - C[1]) + B[0] * (C[1] - A[1]) + C[0] * (A[1] - B[1]))
        O = np.array([((A @ A) * (B[1] - C[1]) + (B @ B) * (C[1] - A[1]) + (C @ C) * (A[1] - B[1])) / d,
                      ((A @ A) * (C[0] - B[0]) + (B @ B) * (A[0] - C[0]) + (C @ C) * (B[0] - A[0])) / d])
        R = float(np.linalg.norm(A - O))
        H = A + B + C - 2 * O
        line([A, B, C], closed=True)
        circle(O, R)
        for P, Q, S in ((A, B, C), (B, C, A), (C, A, B)):
            t = float((P - Q) @ (S - Q) / ((S - Q) @ (S - Q)))
            line([P, Q + t * (S - Q)])
        circle(0.5 * (O + H), 0.5 * R)
        e = (H - O) / np.linalg.norm(H - O)
        line([O - 0.28 * e, H + 0.28 * e])
    elif kind == "ptolemy":                               # cyclic quadrilateral with its diagonals
        ang = np.radians([205.0, 322.0, 48.0, 128.0])
        P = np.stack([np.cos(ang), np.sin(ang)], axis=-1) * 0.82
        circle((0.0, 0.0), 0.82)
        line(P, closed=True)
        line([P[0], P[2]])
        line([P[1], P[3]])
    elif kind == "pythagoras":                            # right triangle with the three squares
        a, b = 0.42, 0.56
        o = np.array([-0.10, -0.12])
        A, B, C = o, o + np.array([b, 0.0]), o + np.array([0.0, a])
        line([A, B, C], closed=True)
        line([A, B, B + np.array([0.0, -b]), A + np.array([0.0, -b])], closed=True)
        line([A, C, C + np.array([-a, 0.0]), A + np.array([-a, 0.0])], closed=True)
        n = np.array([a, b])
        line([B, C, C + n, B + n], closed=True)
    else:
        raise ValueError(kind)
    o = link(bpy.data.objects.new(name, cu), coll)
    o.matrix_world = matrix
    return o


def stele(x, y, z, facing, kind, coll, w=2.5, h=3.7, d=0.46):
    """Standing marble slab with a gold figure. `facing` is the compass angle its front looks towards."""
    yaw = facing + math.pi / 2                            # the slab's front is its local -y
    R = Matrix.Rotation(yaw, 4, "Z")
    b = Blocks()
    b.box(-w / 2 - 0.25, w / 2 + 0.25, -d / 2 - 0.2, d / 2 + 0.2, -0.4, 0.38)
    b.box(-w / 2, w / 2, -d / 2, d / 2, 0.38, 0.38 + h)
    o = b.build("stele", marble(), coll, bevel=0.03, track=False)
    o.matrix_world = Matrix.Translation((x, y, z)) @ R
    gold_diagram("figure_%s" % kind, kind, 0.5 * w * 0.92,
                 Matrix.Translation((x, y, z)) @ R @ Matrix.Translation((0.0, -d / 2 - 0.022, 0.38 + 0.53 * h)) @ Matrix.Rotation(math.pi / 2, 4, "X"), coll)
    r = 0.5 * w + 0.4
    BOUNDS.append(("stele", np.array([x - r, y - r, z]), np.array([x + r, y + r, z + h + 0.4])))


def pedestal(blocks, x, y, z):
    """Classical pedestal: stepped base, die, cap. Returns the height of its top."""
    blocks.box(x - 0.82, x + 0.82, y - 0.82, y + 0.82, z - 0.4, z + 0.16)
    blocks.box(x - 0.70, x + 0.70, y - 0.70, y + 0.70, z + 0.16, z + 0.30)
    blocks.box(x - 0.58, x + 0.58, y - 0.58, y + 0.58, z + 0.30, z + 1.20)
    blocks.box(x - 0.66, x + 0.66, y - 0.66, y + 0.66, z + 1.20, z + 1.30)
    blocks.box(x - 0.76, x + 0.76, y - 0.76, y + 0.76, z + 1.30, z + 1.44)
    return z + 1.44


def inset_faces(v, faces, keep=0.84):
    """Adds a smaller copy of each face inside it. The extra vertices lie in the flat of the face, which is
    what lets the shader tell the worn edges of a solid from the middle of its faces."""
    v = [np.asarray(p, dtype=np.float64) for p in v]
    out = []
    for f in faces:
        c = np.mean([v[i] for i in f], axis=0)
        inner = []
        for i in f:
            inner.append(len(v))
            v.append(c + keep * (v[i] - c))
        n = len(f)
        for k in range(n):
            out.append([f[k], f[(k + 1) % n], inner[(k + 1) % n], inner[k]])
        out.append(inner)
    return np.array(v), out


def carved_solid(kind, radius, x, y, z, turn, coll):
    """A Platonic solid cast in bronze, resting flat on one face."""
    v, f = platonic(kind, radius)
    p = v[f[0]]
    n = np.cross(p[1] - p[0], p[2] - p[1])
    n /= np.linalg.norm(n)
    down = np.array([0.0, 0.0, -1.0])
    axis = np.cross(n, down)
    if np.linalg.norm(axis) < 1e-9:
        R = Matrix.Identity(4) if n[2] < 0 else Matrix.Rotation(math.pi, 4, "X")
    else:
        R = Matrix.Rotation(math.acos(float(np.clip(n @ down, -1.0, 1.0))), 4, [float(a) for a in axis / np.linalg.norm(axis)])
    R = Matrix.Rotation(turn, 4, "Z") @ R
    rv = np.array([list(R @ Vector([float(c) for c in q])) for q in v])
    zc = z - float(rv[:, 2].min())
    iv, jf = inset_faces(rv, f)
    o = poly_mesh("solid_%s" % kind, iv, jf, patina_bronze(), coll)
    o.matrix_world = Matrix.Translation((x, y, zc))
    bev = o.modifiers.new("bevel", "BEVEL")
    bev.width = 0.035 * radius
    bev.segments = 3
    bev.limit_method = "ANGLE"
    BOUNDS.append(("solid", np.array([x - radius, y - radius, z - 1.5]), np.array([x + radius, y + radius, zc + radius])))


def build_details():
    import bl_assets
    coll = collection("built")
    # --- the avenue before the gate: the five Platonic solids in gold, on marble plinths
    plinths = Blocks()
    solids = ("tetrahedron", "cube", "octahedron", "dodecahedron", "icosahedron")
    for sgn in (-1.0, 1.0):                                # a formal avenue: the five solids down each side
        for i, kind in enumerate(solids):
            x, y = -36.0 + 6.4 * i, sgn * 8.4
            top = pedestal(plinths, x, y, 0.0)
            carved_solid(kind, 0.86, x, y, top, 0.35 * i * sgn, coll)
    # --- a rearing horse on a tall pedestal at each end of the gate, turned a little towards the visitor
    horse = bl_assets.load_model("horse_statue_01")[0]
    for slot in range(len(horse.data.materials)):
        horse.data.materials[slot] = marble()
    hs = 5.4 / horse["size"][2]
    for sgn in (-1.0, 1.0):
        x, y = -8.5, sgn * 16.2
        plinths.box(x - 2.5, x + 2.5, y - 1.9, y + 1.9, -0.5, 0.45)
        plinths.box(x - 2.2, x + 2.2, y - 1.6, y + 1.6, 0.45, 3.1)
        plinths.box(x - 2.4, x + 2.4, y - 1.8, y + 1.8, 3.1, 3.4)
        bl_assets.place(horse, (x, y, 3.4 - 0.004 * hs), math.radians(18.0) * sgn, hs, coll=coll)   # the model faces its -x
        BOUNDS.append(("horse", np.array([x - 2.6, y - 2.0, 0.0]), np.array([x + 2.6, y + 2.0, 3.4 + 5.5])))
    # --- colossal busts and inscribed slabs on the stair landings, looking across the way
    bust = bl_assets.load_model("marble_bust_01")[0]
    kinds = ("euler", "ptolemy", "pythagoras")
    k = 0
    for s in W.SEGMENTS:
        x0, x1, z0 = s["x0"], s["x1"], s["z0"]
        if s["kind"] != "flat" or x1 > 1295.0:
            continue
        hw = float(W.half_width(0.5 * (x0 + x1))) - 2.0
        xc = 0.5 * (x0 + x1)
        brazier(x1 - 1.3, hw - 2.4, z0, coll)
        brazier(x1 - 1.3, -(hw - 2.4), z0, coll)
        if hw > 8.0:
            plinths.box(xc - 1.0, xc + 1.0, hw - 4.4, hw - 2.4, z0, z0 + 2.1)
            sc = 3.1 / bust["size"][2]
            bl_assets.place(bust, (xc, hw - 3.4, z0 + 2.1), 0.0, sc, coll=coll)
            BOUNDS.append(("bust", np.array([xc - 1.3, hw - 4.7, z0]), np.array([xc + 1.3, hw - 2.1, z0 + 5.3])))
            stele(x0 + 2.6, hw - 3.0, z0, -math.pi / 2, kinds[k % 3], coll)
            k += 1
    for sgn in (-1.0, 1.0):
        brazier(-5.5, sgn * 11.0, 0.0, coll)
        zs = float(W.route_z_raw(7.5))
        plinths.box(6.0, 9.0, sgn * 7.4 - 1.7, sgn * 7.4 + 1.7, zs - 2.0, zs + 0.2)     # footing beside the first steps
        stele(7.5, sgn * 7.4, zs + 0.2, math.pi, kinds[0 if sgn > 0 else 1], coll)
    plinths.build("plinths", marble(), coll, bevel=0.03)
    # --- fires to follow: close together through the cloud, sparser above it
    n = 0
    xs = list(np.arange(408.0, 625.0, 21.0)) + list(np.arange(672.0, 1175.0, 46.0))
    flats = [(s["x0"] - 5.0, s["x1"] + 5.0) for s in W.SEGMENTS if s["kind"] == "flat"]
    on_terrace = lambda x: any(a <= x <= b for a, b in flats)
    fire_x = []
    for i, x in enumerate(xs):
        if on_terrace(x):
            continue
        fire_x.append(x)
        for sgn in ((-1.0, 1.0) if x < 625.0 else ((1.0,) if i % 2 else (-1.0,))):
            y = sgn * (float(W.half_width(x)) + 1.1)
            brazier(x, y, float(W.height(x, y)) - 0.05, coll, power=3200.0)
            n += 1
    # --- small gateways where each stretch of the upper stair begins, and monument columns beside it
    gate_col = column_mesh("col_small", 6.2, 0.46, 0.37)
    gb, gt = Blocks(), Blocks()
    for s in W.SEGMENTS:
        if s["kind"] == "path" and s["x1"] - s["x0"] > 60.0:
            x, z = s["x0"] + 3.0, float(W.route_z_raw(s["x0"] + 3.0))
            gb.box(x - 0.8, x + 0.8, -4.7, -2.6, z - 3.0, z + 0.25)
            gb.box(x - 0.8, x + 0.8, 2.6, 4.7, z - 3.0, z + 0.25)
            for y in (-3.6, 3.6):
                put(gate_col, x, y, z + 0.25, coll=coll, name="small_gate_col")
            top = entablature(gb, gt, x - 0.62, x + 0.62, -4.45, 4.45, z + 0.25 + 6.2, 0.62, 0.58, 0.26)
            pediment("small_gate_pediment", x - 0.8, -4.75, 4.75, top, 1.25, 1.6, coll)
    votive = column_mesh("col_votive", 8.6, 0.50, 0.41)
    n_votive = 0
    for i, x in enumerate(np.arange(424.0, 1172.0, 37.0)):
        if on_terrace(x) or any(abs(x - fx) < 4.0 for fx in fire_x):
            continue
        sgn = 1.0 if i % 3 == 2 else -1.0                              # mostly on the open side, where the camera sees them
        y = sgn * (float(W.half_width(x)) + 2.3)
        z = float(W.route_z_raw(x))
        gb.box(x - 0.95, x + 0.95, y - 0.95, y + 0.95, z - 9.0, z + 0.5)
        put(votive, x, y, z + 0.5, coll=coll, name="votive_col")
        carved_solid(solids[n_votive % 5], 0.66, x, y, z + 0.5 + 8.6, 0.4 * n_votive, coll)
        n_votive += 1
    gb.build("upper_blocks", marble(), coll, bevel=0.03)
    gt.build("upper_triglyphs", marble(), coll, bevel=0.012, track=False)
    log("details: %d monument columns" % n_votive)
    # --- the summit: fires before the temple and at the head of the last stair
    for x, y in ((1293.5, -7.6), (1293.5, 7.6), (1364.5, -6.0), (1364.5, 22.0)):
        brazier(x, y, PLATEAU, coll, power=4200.0)
    log("details: %d fires along the path, %d on the terraces and summit" % (n, _BRAZIER["n"] - n))


def build_shrines():
    """Round shrines on walled terraces out on the open slope, so there is marble in the middle of the view
    and not only beside the stair. Each has a fire burning inside."""
    coll = collection("built")
    col = column_mesh("col_shrine", 6.0, 0.44, 0.36)
    walls = Blocks()
    n = 0
    for x in SHRINE_X:
        yc = -(float(W.half_width(x)) + SHRINE_OFFSET)
        zp = float(W.height(x, yc + 7.0)) + 1.5                     # level with the slope on the uphill side
        walls.box(x - 7.0, x + 7.0, yc - 7.0, yc + 7.0, zp - 40.0, zp)          # terrace on its retaining wall
        walls.box(x - 7.4, x + 7.4, yc - 7.4, yc + 7.4, zp - 40.0, zp - 1.3)    # a wider course round the foot of it
        r = 4.3
        for name, prof in (("shrine_floor", [(0.0, zp), (5.5, zp), (5.5, zp + 0.28), (5.1, zp + 0.28), (5.1, zp + 0.56), (0.0, zp + 0.56)]),
                           ("shrine_ring", [(3.75, zp + 6.56), (4.85, zp + 6.56), (4.85, zp + 7.2), (4.92, zp + 7.2), (4.92, zp + 7.75),
                                            (5.25, zp + 7.75), (5.25, zp + 8.0), (3.75, zp + 8.0), (3.75, zp + 6.56)]),
                           ("shrine_roof", [(5.3, zp + 8.0), (5.3, zp + 8.12), (0.0, zp + 10.4), (0.0, zp + 8.0)])):
            v, f = lathe(prof, 56)
            o = poly_mesh(name, v, f, marble(), coll, smooth=False)
            o.location = (x, yc, 0.0)
        for k in range(8):
            a = 2 * math.pi * (k + 0.5) / 8
            put(col, x + r * math.cos(a), yc + r * math.sin(a), zp + 0.56, coll=coll, name="shrine_col")
        brazier(x, yc, zp + 0.56, coll, power=5200.0)
        BOUNDS.append(("shrine", np.array([x - 7.4, yc - 7.4, zp - 40.0]), np.array([x + 7.4, yc + 7.4, zp + 10.4])))
        n += 1
    walls.build("shrine_terraces", paving(), coll, bevel=0.05, track=False)
    log("shrines: %d" % n)
