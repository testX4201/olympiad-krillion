"""Local dry run of the scene-building code with stand-ins for Blender's modules.

No Blender and no GPU: `bpy` and `mathutils` are replaced by small fakes, so every placement
computation, bounds check and camera-clearance check runs exactly as it will on the render box,
and typos or wrong arguments in the builder code show up here instead of ten minutes into a job.
It cannot check anything Blender itself does (node sockets, modifiers, importers).

  python3 tools/dryrun.py            # build props + scatter, run the camera check, print a summary
"""
import math
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "olympus"))


# ------------------------------------------------------------------ fake mathutils
class Vector:
    def __init__(self, v=(0.0, 0.0, 0.0)):
        self.v = np.array([float(c) for c in v], dtype=np.float64)

    def __iter__(self):
        return iter(self.v.tolist())

    def __getitem__(self, i):
        return float(self.v[i])

    def __len__(self):
        return len(self.v)

    def to_track_quat(self, *_):
        return Any()


class Matrix:
    def __init__(self, m=None):
        self.m = np.eye(4) if m is None else np.array(m, dtype=np.float64)

    @staticmethod
    def Identity(n):
        return Matrix()

    @staticmethod
    def Translation(v):
        m = np.eye(4)
        m[:3, 3] = [float(c) for c in v]
        return Matrix(m)

    @staticmethod
    def Scale(s, n):
        m = np.eye(4)
        m[:3, :3] *= float(s)
        return Matrix(m)

    @staticmethod
    def Rotation(angle, n, axis):
        if isinstance(axis, str):
            axis = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis]
        a = np.array([float(c) for c in axis])
        a /= np.linalg.norm(a)
        c, s = math.cos(angle), math.sin(angle)
        K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
        m = np.eye(4)
        m[:3, :3] = c * np.eye(3) + s * K + (1 - c) * np.outer(a, a)
        return Matrix(m)

    def __matmul__(self, other):
        if isinstance(other, Matrix):
            return Matrix(self.m @ other.m)
        if isinstance(other, Vector):
            return Vector((self.m @ np.append(other.v, 1.0))[:3])
        return NotImplemented


# ------------------------------------------------------------------ fake bpy
class Any:
    """Accepts any attribute, call, item or iteration, and remembers what was stored in it."""

    def __init__(self, **kw):
        object.__setattr__(self, "_items", {})
        for k, v in kw.items():
            object.__setattr__(self, k, v)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        v = Any()
        object.__setattr__(self, name, v)
        return v

    def __call__(self, *a, **k):
        return Any()

    def __getitem__(self, k):
        if k not in self._items:
            self._items[k] = Any()
        return self._items[k]

    def __setitem__(self, k, v):
        self._items[k] = v

    def __contains__(self, k):
        return k in self._items

    def keys(self):
        return list(self._items)

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0

    def __bool__(self):
        return False

    def copy(self):
        c = Any()
        for k, v in self.__dict__.items():
            object.__setattr__(c, k, v)
        object.__setattr__(c, "_items", dict(self._items))
        return c


class Slots(list):
    """Material slots: a list that also answers to .append the way Blender's does."""


class Registry:
    def __init__(self, kind):
        self.kind = kind
        self.items = {}

    def new(self, name, *args, **kw):
        o = Any(name=name)
        if self.kind == "objects":
            object.__setattr__(o, "data", args[0] if args else None)
            object.__setattr__(o, "type", "MESH")
        if self.kind in ("meshes", "curves", "volumes"):
            object.__setattr__(o, "materials", Slots())
        base, k = name, 0
        while name in self.items:
            k += 1
            name = "%s.%03d" % (base, k)
        self.items[name] = o
        return o

    def load(self, *a, **k):
        return Any()

    def get(self, name):
        return self.items.get(name)

    def __getitem__(self, name):
        return self.items[name]

    def remove(self, o):
        for k, v in list(self.items.items()):
            if v is o:
                del self.items[k]

    def __iter__(self):
        return iter(list(self.items.values()))


bpy = types.ModuleType("bpy")
bpy.data = Any()
for kind in ("objects", "meshes", "materials", "collections", "curves", "volumes", "lights", "textures", "images",
             "fonts", "worlds", "cameras"):
    object.__setattr__(bpy.data, kind, Registry(kind))
bpy.context = Any()
bpy.ops = Any()
bpy.types = Any()
object.__setattr__(bpy.types, "NodeSocket", Any)
mathutils = types.ModuleType("mathutils")
mathutils.Matrix, mathutils.Vector, mathutils.Quaternion = Matrix, Vector, Any
sys.modules["bpy"] = bpy
sys.modules["mathutils"] = mathutils

import bl_util  # noqa: E402

bl_util.asset = lambda *parts: "/dev/null/" + "/".join(parts)
LOG = []
bl_util.log = lambda msg: (LOG.append(msg), print("  " + msg))[0]

import world as W  # noqa: E402
import bl_assets  # noqa: E402
import bl_props  # noqa: E402

# sizes and facings as measured from the real glTF files (tools: see the numbers in the job reports)
MODELS = {
    "marble_bust_01": [dict(size=[0.27, 0.30, 0.51])],
    "horse_statue_01": [dict(size=[0.17, 0.11, 0.22])],
    "mountainside": [dict(size=[10.21, 5.25, 10.52], facing=[0.07, -0.96, 0.23], rim_h=-0.6, top_h=2.4)],
    "namaqualand_cliff_01": [dict(size=[8.28, 4.39, 4.96], facing=[0.08, -0.84, 0.53], rim_h=-0.4, top_h=1.9)],
    "namaqualand_cliff_02": [dict(size=[20.23, 6.59, 7.18], facing=[-0.08, -0.76, 0.65], rim_h=-0.5, top_h=2.6)],
    "rock_face_01": [dict(size=[4.95, 3.83, 3.56], facing=[-0.03, -0.71, 0.71], rim_h=-0.3, top_h=1.5)],
    "rock_face_02": [dict(size=[2.71, 2.13, 2.47], facing=[-0.11, -0.83, 0.55], rim_h=-0.2, top_h=0.9)],
}
PLACED = []


def fake_load_model(asset_id):
    out = []
    for spec in MODELS.get(asset_id, [dict(size=[2.0, 2.0, 1.5])]):
        o = Any(name=asset_id)
        object.__setattr__(o, "data", Any(materials=Slots([Any(), Any()])))
        for k, v in spec.items():
            o[k] = v
        out.append(o)
    return out


def fake_place(proto, loc, yaw=0.0, scale=1.0, tilt=(0.0, 0.0), coll=None):
    PLACED.append((proto.name, [float(v) for v in loc], float(scale)))
    return Any()


bl_assets.load_model = fake_load_model
bl_assets.place = fake_place
bl_assets.retint = lambda *a, **k: None


def main():
    print("props:")
    gap = bl_props.build_props()
    n_built = len(bl_props.BOUNDS)
    print("rocks / cliffs / plants:")
    r = bl_assets.scatter_rocks()
    c = bl_assets.scatter_cliffs()
    p = bl_assets.scatter_plants()
    clear = W.camera_clearance(4000)
    names = {}
    for name, _, _ in PLACED:
        names[name] = names.get(name, 0) + 1
    print("summary: %d tracked solids, nearest to camera %.2f m; terrain clearance min %.2f m" % (n_built, gap, clear.min()))
    print("placed:", r, c, p)
    cl = [(n, l, s) for n, l, s in PLACED if n in bl_assets.CLIFFS]
    if cl:
        xs = np.array([l[0] for _, l, _ in cl])
        print("cliffs by stretch of the route:", np.histogram(xs, bins=[100, 300, 500, 700, 900, 1100, 1300])[0].tolist(),
              " widths %.0f..%.0f m" % (min(s * MODELS[n][0]["size"][0] for n, _, s in cl), max(s * MODELS[n][0]["size"][0] for n, _, s in cl)))
    bad = [m for m in LOG if m.startswith("WARN") or m.startswith("ERROR")]
    print("warnings:", bad or "none")


main()
