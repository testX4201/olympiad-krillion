"""Terrain: three nested meshes (dense displaced core by the route, mid, far) sharing one definition
of what the surface is made of. The surface type is decided here in numpy and handed to the shader as
vertex attributes, so the rocks the geometry bulges with are the rocks the texture shows.
"""
import math

import bpy
import numpy as np

import world as W
from bl_util import Timer, asset, collection, grid_faces, link, load_image, log, mesh_from_arrays, new_material

CORE_X = (-80.0, 1500.0)
CORE_Y = (-64.0, 56.0)
#          id                  tile  rot   amplitude (m)
LAYERS = {
    "g1": ("forrest_ground_01", 4.0, 0.0, 0.05),
    "g2": ("rocky_terrain_02", 9.0, 0.6, 0.10),
    "s1": ("gray_rocks", 5.0, 1.1, 0.22),
    "s2": ("rocks_ground_01", 6.5, 0.3, 0.10),
    "sn": ("snow_02", 7.0, 0.4, 0.06),
    "r1": ("rock_boulder_dry", 7.0, 0.0, 0.30),
    "r2": ("marble_rock_01", 11.0, 0.0, 0.45),
}
_CPU_MAPS = {}


def surface_attrs(X, Y, Z, n, route, wall):
    """Mix factors for the material layers, in the order they are stacked."""
    s = W.SEED
    slope = 1.0 - n[..., 2]
    nA = W.fbm(X / 280.0, Y / 280.0, 3, s + 50)
    nB = W.fbm(X / 36.0, Y / 36.0, 3, s + 51)
    nC = W.fbm(X / 4.5, Y / 4.5, 2, s + 52)
    rock = W.smoothstep(slope + 0.05 * nC + 0.15 * wall, 0.20, 0.36) * (1.0 - 0.8 * route)
    veg = 1.0 - W.smoothstep(Z + 70.0 * nA + 15.0 * nB, 150.0, 290.0)
    scree = np.maximum(1.0 - veg, 0.7 * W.smoothstep(slope, 0.10, 0.20))
    snow = W.smoothstep(Z + 75.0 * nA + 20.0 * nB, 395.0, 470.0) * (1.0 - W.smoothstep(slope + 0.04 * nC, 0.30, 0.55))
    snow = snow * (1.0 - route * W.paved(X))
    return {
        "m_scree": scree, "m_trail": 0.85 * route, "m_rock": rock, "m_snow": snow, "wall": wall,
        "f_g": W.smoothstep(0.5 + 0.5 * nB, 0.42, 0.62),
        "f_s": W.smoothstep(0.5 + 0.5 * W.fbm(X / 21.0, Y / 21.0, 2, s + 53), 0.38, 0.62),
        "f_r": W.smoothstep(0.5 + 0.5 * W.fbm(X / 29.0, Y / 29.0, 2, s + 54), 0.40, 0.62),
    }


def grid_normals(xs, ys, Z):
    gx = np.gradient(Z, xs, axis=0)
    gy = np.gradient(Z, ys, axis=1)
    n = np.stack([-gx, -gy, np.ones_like(Z)], axis=-1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


# ------------------------------------------------------------------ CPU copies of the height maps
def _cpu_map(tid, size=128):
    if tid not in _CPU_MAPS:
        img = load_image(asset("tex", tid, "disp.png"), "Non-Color")
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        a = px.reshape(h, w, 4)[..., 0]
        f = h // size
        _CPU_MAPS[tid] = a[:size * f, :size * f].reshape(size, f, size, f).mean(axis=(1, 3)).astype(np.float64) - float(a.mean())
    return _CPU_MAPS[tid]


def _bilinear(img, u, v):
    h, w = img.shape
    x = u * w - 0.5
    y = v * h - 0.5
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx = x - x0
    fy = y - y0
    x0 %= w
    y0 %= h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    return (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy


def _planar(key, a, b):
    """Height sample for layer `key` on the plane with coordinates (a, b); mirrors the shader's Mapping node."""
    tid, tile, rot, amp = LAYERS[key]
    a = a / tile
    b = b / tile
    c, s = math.cos(rot), math.sin(rot)
    return amp * _bilinear(_cpu_map(tid), a * c - b * s, a * s + b * c)


def _triplanar(key, X, Y, Z, n):
    w = np.abs(n) ** 4
    w = w / w.sum(axis=-1, keepdims=True)
    return w[..., 0] * _planar(key, Y, Z) + w[..., 1] * _planar(key, X, Z) + w[..., 2] * _planar(key, X, Y)


def displacement(X, Y, Z, n, a, route):
    """Outward displacement in metres for the dense core mesh."""
    s = W.SEED
    slope = 1.0 - n[..., 2]
    d = _planar("g1", X, Y) * (1 - a["f_g"]) + _planar("g2", X, Y) * a["f_g"]
    d_scree = _planar("s2", X, Y) * (1 - a["f_s"]) + _planar("s1", X, Y) * a["f_s"]
    d = d + (d_scree - d) * a["m_scree"]
    d = d + (0.8 * _planar("s2", X, Y) - d) * a["m_trail"]
    d_rock = _triplanar("r1", X, Y, Z, n) * (1 - a["f_r"]) + _triplanar("r2", X, Y, Z, n) * a["f_r"]
    beds = (Z + 0.16 * X + 0.09 * Y + 5.0 * W.fbm(X / 60.0, Y / 60.0, 3, s + 60)) / 3.4      # tilted, wandering beds
    patch = W.smoothstep(W.fbm(X / 85.0, Y / 85.0, 2, s + 64), -0.25, 0.35)
    d_rock = d_rock + 0.26 * np.tanh(2.5 * np.sin(2.0 * np.pi * beds)) * W.smoothstep(slope, 0.40, 0.66) * patch
    d_rock = d_rock + 0.34 * (W.ridged((X + 0.7 * Z) / 3.2, (Y + 0.5 * Z) / 3.2, 2, s + 61) - 0.5)
    d_rock = d_rock + 0.12 * (W.ridged((X + 0.6 * Z) / 1.1, (Y + 0.8 * Z) / 1.1, 1, s + 62) - 0.5)
    d = d + (d_rock - d) * a["m_rock"]
    d_snow = _planar("sn", X, Y) + 0.22 * W.fbm(X / 6.0, Y / 6.0, 2, s + 63)
    d = d + (d_snow - d) * a["m_snow"]
    return d * (1.0 - route * W.paved(X))


# ------------------------------------------------------------------ meshes
def _finish(name, P, faces, attrs, n, pbase, mat, coll):
    me = mesh_from_arrays(name, P.reshape(-1, 3), faces)
    for k, v in attrs.items():
        a = me.attributes.new(k, "FLOAT", "POINT")
        a.data.foreach_set("value", np.ascontiguousarray(v, dtype=np.float32).ravel())
    for k, v in (("nbase", n), ("pbase", pbase)):
        a = me.attributes.new(k, "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", np.ascontiguousarray(v, dtype=np.float32).ravel())
    obj = link(bpy.data.objects.new(name, me), coll)
    me.materials.append(mat)
    return obj


def build_terrain(job):
    coll = collection("terrain")
    step = float(job.get("core_step", 0.3))
    mat_core = terrain_material("terrain_core", 0.45)
    mat = terrain_material("terrain", 1.0)

    with Timer("terrain: core (%.2f m)" % step):
        xs = np.arange(CORE_X[0], CORE_X[1] + 0.5 * step, step)
        ys = np.arange(CORE_Y[0], CORE_Y[1] + 0.5 * step, step)
        masks = {}
        Z = W.height(xs[:, None], ys[None, :], masks=masks)
        X, Y = np.meshgrid(xs, ys, indexing="ij")
        n = grid_normals(xs, ys, Z)
        a = surface_attrs(X, Y, Z, n, masks["route"], masks["wall"])
        d = displacement(X, Y, Z, n, a, masks["route"])
        inside = np.minimum(np.minimum(X - xs[0], xs[-1] - X), np.minimum(Y - ys[0], ys[-1] - Y))
        d = d * W.smoothstep(inside, 0.0, 6.0)                     # meet the mid mesh cleanly at the border
        base = np.stack([X, Y, Z], axis=-1)
        core = _finish("terrain_core", base + n * d[..., None], grid_faces(len(xs), len(ys)), a, n, base, mat_core, coll)
        log("terrain: core %d verts, displacement %.2f..%.2f m" % (X.size, float(d.min()), float(d.max())))

    with Timer("terrain: mid"):
        mxs, mys = W.near_grid()
        masks = {}
        Z = W.height(mxs[:, None], mys[None, :], masks=masks)
        X, Y = np.meshgrid(mxs, mys, indexing="ij")
        n = grid_normals(mxs, mys, Z)
        a = surface_attrs(X, Y, Z, n, masks["route"], masks["wall"])
        inside = np.minimum(np.minimum(X - xs[0], xs[-1] - X), np.minimum(Y - ys[0], ys[-1] - Y))
        base = np.stack([X, Y, Z], axis=-1)
        P = base.copy()
        P[..., 2] -= 1.2 * W.smoothstep(inside, 0.0, 4.0)          # pass underneath the core
        deep = inside > 8.0
        cell_deep = deep[:-1, :-1] & deep[1:, :-1] & deep[1:, 1:] & deep[:-1, 1:]
        _finish("terrain_mid", P, grid_faces(len(mxs), len(mys), keep=~cell_deep), a, n, base, mat, coll)
        n_mid = X.size

    with Timer("terrain: far"):
        fx, fy = W.far_grid()
        Z = W.height(fx[:, None], fy[None, :], detail=False)
        X, Y = np.meshgrid(fx, fy, indexing="ij")
        n = grid_normals(fx, fy, Z)
        zero = np.zeros_like(Z)
        a = surface_attrs(X, Y, Z, n, zero, zero)
        within = (X > mxs[0]) & (X < mxs[-1]) & (Y > mys[0]) & (Y < mys[-1])
        base = np.stack([X, Y, Z], axis=-1)
        P = base.copy()
        P[..., 2] -= np.where(within, 6.0, 0.0)
        m = 70.0
        deep = (X > mxs[0] + m) & (X < mxs[-1] - m) & (Y > mys[0] + m) & (Y < mys[-1] - m)
        cell_deep = deep[:-1, :-1] & deep[1:, :-1] & deep[1:, 1:] & deep[:-1, 1:]
        _finish("terrain_far", P, grid_faces(len(fx), len(fy), keep=~cell_deep), a, n, base, mat, coll)
    log("terrain: mid %d verts, far %d verts" % (n_mid, X.size))
    return core


# ------------------------------------------------------------------ shader
_MEAN = {}


def _mean_color(tid):
    """Average colour of a layer's texture, scene-linear RGBA. Far from the camera the layer fades to this,
    because a tiled texture seen from hundreds of metres away shows its repeat as a grid."""
    if tid not in _MEAN:
        img = bpy.data.images.load(asset("tex", tid, "diff.jpg"), check_existing=False)
        img.scale(48, 48)
        px = np.empty(48 * 48 * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        rgb = px.reshape(-1, 4)[:, :3].astype(np.float64)
        lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)      # the file is sRGB
        m = lin.mean(axis=0)
        _MEAN[tid] = (float(m[0]), float(m[1]), float(m[2]), 1.0)
    return _MEAN[tid]


def terrain_material(name, bump_scale):
    mat, N = new_material(name)
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")

    def fattr(k):
        return N.new("ShaderNodeAttribute", attribute_name=k).outputs["Fac"]

    pb = N.new("ShaderNodeAttribute", attribute_name="pbase").outputs["Vector"]
    nb = N.new("ShaderNodeAttribute", attribute_name="nbase").outputs["Vector"]
    px, py, pz = N.separate_xyz(pb)
    ax, ay, az = N.separate_xyz(N.vmath("ABSOLUTE", nb))
    wx, wy, wz = (N.math("POWER", v, 4.0) for v in (ax, ay, az))
    wsum = N.math("ADD", N.math("ADD", wx, wy), wz)
    wz_n = N.math("DIVIDE", wz, wsum)
    wy_xy = N.math("DIVIDE", wy, N.math("MAXIMUM", N.math("ADD", wx, wy), 1e-6))
    planes = {"xy": pb, "yz": N.combine_xyz(py, pz, 0.0), "xz": N.combine_xyz(px, pz, 0.0)}

    def sample(key, kind, plane):
        tid, tile, rot, _ = LAYERS[key]
        vec = N.mapping(planes[plane], scale=(1.0 / tile,) * 3, rotation=(0.0, 0.0, rot if plane == "xy" else 0.0))
        fn = "diff.jpg" if kind == "c" else "disp.png"
        return N.image(asset("tex", tid, fn), vec, "sRGB" if kind == "c" else "Non-Color", box=False)

    def flat(key):
        amp = LAYERS[key][3]
        return sample(key, "c", "xy"), N.math("MULTIPLY", sample(key, "h", "xy"), amp)

    def tri(key):
        amp = LAYERS[key][3]
        col = N.mix_rgb(wz_n, N.mix_rgb(wy_xy, sample(key, "c", "yz"), sample(key, "c", "xz")), sample(key, "c", "xy"))
        hgt = N.mix_f(wz_n, N.mix_f(wy_xy, sample(key, "h", "yz"), sample(key, "h", "xz")), sample(key, "h", "xy"))
        return col, N.math("MULTIPLY", hgt, amp)

    g1c, g1h = flat("g1")
    g2c, g2h = flat("g2")
    s1c, s1h = flat("s1")
    s2c, s2h = flat("s2")
    snc, snh = flat("sn")
    r1c, r1h = tri("r1")
    r2c, r2h = tri("r2")
    f_g, f_s, f_r = fattr("f_g"), fattr("f_s"), fattr("f_r")
    m_scree, m_trail, m_rock, m_snow = fattr("m_scree"), fattr("m_trail"), fattr("m_rock"), fattr("m_snow")

    P = N.new("ShaderNodeNewGeometry").outputs["Position"]
    nA = N.noise(P, 0.0035, 3.0)
    nB = N.noise(P, 0.028, 4.0)
    nC = N.noise(P, 0.22, 4.0)
    far = N.math("MULTIPLY", N.smoothstep(N.new("ShaderNodeCameraData").outputs["View Distance"], 130.0, 600.0), 0.82)

    def mean(key):
        return _mean_color(LAYERS[key][0])

    ground_c = N.mix_rgb(far, N.mix_rgb(f_g, g1c, g2c), N.mix_rgb(f_g, mean("g1"), mean("g2")))
    ground_h = N.mix_f(f_g, g1h, g2h)
    scree_c = N.mix_rgb(far, N.mix_rgb(f_s, s2c, s1c), N.mix_rgb(f_s, mean("s2"), mean("s1")))
    scree_h = N.mix_f(f_s, s2h, s1h)
    rock_c = N.mix_rgb(far, N.mix_rgb(f_r, r1c, r2c), N.mix_rgb(f_r, mean("r1"), mean("r2")))
    rock_h = N.mix_f(f_r, r1h, r2h)
    snc = N.mix_rgb(far, snc, mean("sn"))
    # limestone beds: horizontal bands in world height, warped so they wander; plus rain streaks
    beds = N.noise(N.combine_xyz(N.math("MULTIPLY", nB, 2.2), 0.0, N.math("MULTIPLY", pz, 0.085)), 1.0, 2.0)
    streak = N.noise(N.mapping(P, scale=(0.06, 0.06, 0.006)), 1.0, 3.0)
    shade = N.math("ADD", N.math("MULTIPLY", N.smoothstep(streak, 0.35, 0.65), 0.20),
                   N.math("ADD", N.math("MULTIPLY", N.smoothstep(beds, 0.35, 0.65), 0.24), N.math("ADD", N.math("MULTIPLY", nA, 0.22), 0.50)))
    rock_c = N.mix_rgb(1.0, rock_c, N.combine_xyz(shade, N.math("MULTIPLY", shade, 0.985), N.math("MULTIPLY", shade, 0.95)), blend="MULTIPLY")
    trail_c = N.mix_rgb(1.0, s2c, (1.25, 1.2, 1.12, 1.0), blend="MULTIPLY")

    col = N.mix_rgb(m_scree, ground_c, scree_c)
    col = N.mix_rgb(m_trail, col, trail_c)
    col = N.mix_rgb(m_rock, col, rock_c)
    col = N.mix_rgb(m_snow, col, N.mix_rgb(1.0, snc, (0.93, 0.96, 1.0, 1.0), blend="MULTIPLY"))
    hgt = N.mix_f(m_scree, ground_h, scree_h)
    hgt = N.mix_f(m_trail, hgt, N.math("MULTIPLY", s2h, 0.8))
    hgt = N.mix_f(m_rock, hgt, rock_h)
    hgt = N.mix_f(m_snow, hgt, snh)
    rough = N.mix_f(m_scree, 0.93, 0.88)
    rough = N.mix_f(m_rock, rough, 0.80)
    rough = N.mix_f(m_snow, rough, N.math("ADD", 0.42, N.math("MULTIPLY", nC, 0.2)))

    col = N.mix_rgb(1.0, col, N.combine_xyz(*(N.math("ADD", 0.84, N.math("MULTIPLY", nB, 0.32)),) * 3), blend="MULTIPLY")   # patchiness at the 30 m scale
    bump = N.new("ShaderNodeBump")
    N.link(N.math("SUBTRACT", 1.0, N.math("MULTIPLY", far, 0.85)), bump.inputs["Strength"])     # the same grid shows in the relief
    bump.inputs["Distance"].default_value = bump_scale
    N.link(hgt, bump.inputs["Height"])
    N.link(col, bsdf.inputs["Base Color"])
    N.link(rough, bsdf.inputs["Roughness"])
    N.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    N.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat
