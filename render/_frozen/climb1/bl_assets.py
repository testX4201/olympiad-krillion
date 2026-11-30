"""Imports the scanned Poly Haven models and places copies of them (shared mesh data) in the scene."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import world as W
from bl_util import Timer, asset, collection, log

INFO = {}       # asset id -> list of dicts describing each imported piece (for the job report)
_PROTOS = {}    # asset id -> list of prototype objects


def _analyse(me):
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    me.calc_loop_triangles()
    t = len(me.loop_triangles)
    nrm = np.empty(t * 3, dtype=np.float32)
    area = np.empty(t, dtype=np.float32)
    me.loop_triangles.foreach_get("normal", nrm)
    me.loop_triangles.foreach_get("area", area)
    nrm = nrm.reshape(-1, 3)
    tot = float(area.sum()) or 1.0
    avg = (nrm * area[:, None]).sum(axis=0) / tot
    return co.min(axis=0), co.max(axis=0), avg, t


def _rim(co, avg):
    """For a one-sided scan (a cliff face with no back): how far its edge sits along the way it faces.
    Returns (unit facing direction, height of the rim along it, height of the highest point along it)."""
    n = np.asarray(avg, dtype=np.float64)
    if np.linalg.norm(n) < 0.2:
        return None
    n = n / np.linalg.norm(n)
    e1 = np.cross(n, [0.0, 0.0, 1.0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    a, b, h = co @ e1, co @ e2, co @ n
    ua = (a - a.min()) / (a.max() - a.min())
    ub = (b - b.min()) / (b.max() - b.min())
    rim = (np.minimum(ua, 1 - ua) < 0.05) | (np.minimum(ub, 1 - ub) < 0.05)
    return [float(v) for v in n], float(np.percentile(h[rim], 88)), float(h.max())


def load_model(asset_id):
    """Import one glTF model. Each mesh object becomes a prototype with its base centred on the origin."""
    if asset_id in _PROTOS:
        return _PROTOS[asset_id]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=asset("models", asset_id, asset_id + ".gltf"))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    protos, info = [], []
    coll = collection("protos")
    for o in new:
        if o.type != "MESH":
            continue
        me = o.data
        me.transform(o.matrix_world)
        lo, hi, avg, tris = _analyse(me)
        centre = np.array([(lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, lo[2]])
        me.transform(Matrix.Translation([-float(v) for v in centre]))
        me.update()
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        rim = _rim(co.reshape(-1, 3).astype(np.float64), avg)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        coll.objects.link(o)
        o.hide_render = True
        o.hide_viewport = True
        size = hi - lo
        o["size"] = [float(v) for v in size]
        o["front"] = [float(v) for v in avg]
        if rim is not None:
            o["facing"], o["rim_h"], o["top_h"] = rim
        protos.append(o)
        info.append({"name": o.name, "size": [round(float(v), 2) for v in size], "tris": int(tris),
                     "avg_normal": [round(float(v), 2) for v in avg], "materials": [m.name for m in me.materials if m],
                     "rim": None if rim is None else [round(rim[1], 2), round(rim[2], 2)]})
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    _PROTOS[asset_id] = protos
    INFO[asset_id] = info
    log("model %-24s %d piece(s): %s" % (asset_id, len(protos), "; ".join("%s %s n=%s" % (i["name"], i["size"], i["avg_normal"]) for i in info[:4])))
    return protos


def retint(asset_ids, saturation, value):
    """Pull scanned rock colours towards the pale limestone of the terrain."""
    seen = set()
    for aid in asset_ids:
        for o in _PROTOS.get(aid, []):
            for mat in o.data.materials:
                if mat is None or mat.name in seen or not mat.use_nodes:
                    continue
                seen.add(mat.name)
                nt = mat.node_tree
                bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf is None or not bsdf.inputs["Base Color"].is_linked:
                    continue
                src = bsdf.inputs["Base Color"].links[0].from_socket
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = saturation
                hsv.inputs["Value"].default_value = value
                nt.links.new(src, hsv.inputs["Color"])
                nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])


def place(proto, loc, yaw=0.0, scale=1.0, tilt=(0.0, 0.0), coll=None):
    o = proto.copy()                       # shares the mesh
    o.hide_render = False
    o.hide_viewport = False
    m = Matrix.Translation(loc) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(tilt[0], 4, "X") \
        @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Scale(scale, 4)
    o.matrix_world = m
    (coll or collection("scatter")).objects.link(o)
    return o


_CAM = None


def camera_distance(points):
    """Distance from each point (n, 3) to the nearest point of the camera path."""
    global _CAM
    if _CAM is None:
        _CAM = W.camera_state(np.linspace(0.0, 1.0, 3000))["pos"]
    points = np.atleast_2d(np.asarray(points, dtype=np.float64))
    out = np.empty(len(points))
    for a in range(0, len(points), 512):
        d = points[a:a + 512, None, :] - _CAM[None, :, :]
        out[a:a + 512] = np.sqrt((d * d).sum(axis=-1)).min(axis=1)
    return out


def clear_of_camera(centre, radius, margin=3.0):
    """True when a sphere at `centre` stays well away from the whole camera path."""
    return float(camera_distance(centre)[0]) > radius + margin


def ground(x, y):
    """Height and steepness (rise over run) of the terrain at arrays of spots."""
    e = 1.5
    z = W.height(x, y)
    steep = np.hypot(W.height(x + e, y) - W.height(x - e, y), W.height(x, y + e) - W.height(x, y - e)) / (2 * e)
    return z, steep


BOULDERS = ["boulder_01", "namaqualand_boulder_03", "namaqualand_boulder_04", "namaqualand_boulder_05",
            "namaqualand_boulder_06", "rock_07", "rock_09", "stone_01", "rock_moss_set_01", "rock_moss_set_02",
            "namaqualand_rocks_01"]
TREES = ["island_tree_01", "island_tree_02"]
SHRUBS = ["searsia_lucida", "wild_rooibos_bush", "shrub_02", "othonna_cerarioides", "searsia_burchellii"]


def _scatter(protos, x, y, target, rng, coll, max_steep, max_z, sink, tilt, by_height=False, margin=2.5):
    """Place one prototype per accepted spot. `target` is the wanted size in metres (largest side, or height)."""
    w = W.half_width(x)
    z, steep = ground(x, y)
    pick = rng.integers(len(protos), size=len(x))
    dims = np.array([p["size"] for p in protos])[pick]
    ref = dims[:, 2] if by_height else dims.max(axis=1)
    scale = target / ref
    centre = np.stack([x, y, z + 0.5 * dims[:, 2] * scale], axis=-1)
    radius = 0.5 * np.maximum(dims[:, 0], dims[:, 1]) * scale
    ok = (np.abs(y) > w + 0.5 + 0.35 * radius) & (steep < max_steep) & (z < max_z) & (camera_distance(centre) > radius + margin)
    n = 0
    for i in np.nonzero(ok)[0]:
        place(protos[pick[i]], (float(x[i]), float(y[i]), float(z[i] - sink * dims[i, 2] * scale[i])),
              float(rng.uniform(0.0, 2.0 * math.pi)), float(scale[i]),
              tilt=(float(rng.uniform(-tilt, tilt)), float(rng.uniform(-tilt, tilt))), coll=coll)
        n += 1
    return n


def _beside_route(rng, n, x0, x1, mean_offset, max_offset, wall_share=0.5):
    x = rng.uniform(x0, x1, n)
    side = np.where(rng.random(n) < wall_share, 1.0, -1.0)
    off = rng.exponential(mean_offset, n)
    keep = off < max_offset
    return x[keep], (side * (W.half_width(x) + 0.7 + off))[keep]


def scatter_rocks():
    rng = np.random.default_rng(W.SEED + 100)
    with Timer("rocks: import"):
        boulders = [p for a in BOULDERS for p in load_model(a)]
        retint(BOULDERS, 0.45, 1.9)
    with Timer("rocks: place"):
        x, y = _beside_route(rng, 2600, -70.0, 1285.0, 12.0, 90.0, 0.55)
        size = np.exp(rng.uniform(np.log(0.6), np.log(4.5), len(x)))
        n = _scatter(boulders, x, y, size, rng, collection("scatter"), 0.6, 1e9, 0.25, 0.25)
    log("rocks placed: %d boulders" % n)
    return {"boulders": n}


CLIFFS = ["mountainside", "namaqualand_cliff_01", "namaqualand_cliff_02", "rock_face_01", "rock_face_02"]


def scatter_cliffs():
    """Scanned cliff faces set into the steep ground beside the way. They are shells with no back, so each
    one is turned to face the way the slope faces, leaned to match it, and pushed in until its edge is buried."""
    import bl_props
    rng = np.random.default_rng(W.SEED + 200)
    with Timer("cliffs: import"):
        protos = [p for a in CLIFFS for p in load_model(a) if "facing" in p.keys()]
        retint(CLIFFS, 0.5, 1.5)
    if not protos:
        raise RuntimeError("no cliff model came in as a one-sided face")
    coll = collection("cliffs")
    built = [(lo, hi) for _, lo, hi in bl_props.BOUNDS]
    blo = np.array([b[0] for b in built])
    bhi = np.array([b[1] for b in built])
    placed = []
    n = 0
    with Timer("cliffs: place"):
        cand = 2600
        x = rng.uniform(130.0, 1285.0, cand)
        side = np.where(rng.random(cand) < 0.4, 1.0, -1.0)
        off = np.where(side > 0, rng.uniform(4.0, 70.0, cand), rng.uniform(4.0, 130.0, cand))
        y = side * (W.half_width(x) + off)
        e = 2.0
        z = W.height(x, y)
        gx = (W.height(x + e, y) - W.height(x - e, y)) / (2 * e)
        gy = (W.height(x, y + e) - W.height(x, y - e)) / (2 * e)
        steep = np.hypot(gx, gy)
        pick = rng.integers(len(protos), size=cand)
        width = np.exp(rng.uniform(np.log(11.0), np.log(34.0), cand))
        for i in rng.permutation(cand):
            if n >= 90:
                break
            if steep[i] < 0.95:
                continue
            pr = protos[pick[i]]
            size = np.array(pr["size"])
            s = float(width[i] / size[0])
            radius = 0.5 * s * float(np.linalg.norm(size))
            down = np.array([-gx[i], -gy[i]]) / steep[i]                     # the way the ground falls
            nt = np.array([-gx[i], -gy[i], 1.0])
            nt /= np.linalg.norm(nt)
            facing = np.array(pr["facing"])
            lean = math.atan2(facing[2], math.hypot(facing[0], facing[1])) - math.atan2(1.0, steep[i])
            lean = float(np.clip(lean, -0.5, 0.5))
            yaw = math.atan2(down[0], -down[1])                              # the model's front is its -y
            centre = np.array([x[i], y[i], z[i]]) - nt * (s * pr["rim_h"] + 0.05 * width[i] + 0.3)
            body = centre + nt * (0.5 * s * (pr["top_h"] + pr["rim_h"]))
            if abs(y[i]) - float(W.half_width(x[i])) < 0.6 * s * max(size[0], size[1]) + 2.0:
                continue
            if float(camera_distance(body)[0]) < radius + 4.0:
                continue
            if any(np.linalg.norm(body - q) < 0.55 * (radius + r) for q, r in placed):
                continue
            d = np.maximum(np.maximum(blo - body, body - bhi), 0.0)
            if len(built) and float(np.linalg.norm(d, axis=1).min()) < radius + 1.5:
                continue
            place(pr, [float(v) for v in centre], yaw, s, tilt=(lean, float(rng.uniform(-0.06, 0.06))), coll=coll)
            placed.append((body, radius))
            n += 1
    log("cliffs placed: %d of %d steep spots" % (n, int((steep >= 0.95).sum())))
    return {"cliffs": n}


def scatter_plants():
    """Olive-like trees and scrub on the lower slopes, thinning out with height."""
    rng = np.random.default_rng(W.SEED + 400)
    with Timer("plants: import"):
        trees = [p for a in TREES for p in load_model(a)]
        shrubs = [p for a in SHRUBS for p in load_model(a)]
        retint(TREES + SHRUBS, 0.95, 1.55)                        # the scans are dark; these stand in morning sun
    coll = collection("plants")
    with Timer("plants: place"):
        hero = np.array([(-12.0, 30.0), (-26.0, 34.0), (10.0, 19.0), (-58.0, 32.0), (-4.0, -46.0), (48.0, -52.0)])
        n_trees = _scatter(trees, hero[:, 0], hero[:, 1], rng.uniform(8.0, 11.0, len(hero)), rng, coll, 0.8, 1e9, 0.03, 0.05, by_height=True)
        x, y = _beside_route(rng, 900, -220.0, 360.0, 60.0, 260.0, 0.55)
        open_view = (y < 0.0) & (x < 150.0) & (rng.random(len(x)) < 0.8)      # keep the view out to sea clear at the start
        x, y = x[~open_view], y[~open_view]
        n_trees += _scatter(trees, x, y, rng.uniform(5.5, 10.5, len(x)), rng, coll, 0.55, 150.0 + rng.uniform(-30, 30, len(x)), 0.03, 0.06, by_height=True)
        x = rng.uniform(-400.0, 1100.0, 1500)                     # the lowland hills on the open side, for scale
        y = -rng.uniform(140.0, 900.0, 1500)
        n_trees += _scatter(trees, x, y, rng.uniform(6.0, 11.0, len(x)), rng, coll, 0.45, 120.0 + rng.uniform(-40, 40, len(x)), 0.03, 0.06, by_height=True)
        x, y = _beside_route(rng, 5000, -150.0, 440.0, 38.0, 160.0, 0.5)
        tall_in_view = (y < 0.0) & (x < 60.0) & (y > -70.0)
        size = np.where(tall_in_view, rng.uniform(0.5, 1.3, len(x)), rng.uniform(0.9, 3.2, len(x)))
        n_shrubs = _scatter(shrubs, x, y, size, rng, coll, 0.85, 185.0 + rng.uniform(-30, 30, len(x)), 0.03, 0.08, by_height=True, margin=1.5)
    log("plants placed: %d trees, %d shrubs" % (n_trees, n_shrubs))
    return {"trees": n_trees, "shrubs": n_shrubs}
