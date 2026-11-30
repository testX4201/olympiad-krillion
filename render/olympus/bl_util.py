"""Small Blender helpers shared by the scene modules (Blender 4.5 API)."""
import os
import time

import bpy
import numpy as np

ASSET_ROOT = os.environ.get("OLYMPUS_ASSETS", "/tmp/olympus/assets")


def log(msg):
    print("OLY %s" % msg, flush=True)


class Timer:
    def __init__(self, label):
        self.label = label

    def __enter__(self):
        self.t = time.time()
        return self

    def __exit__(self, *exc):
        log("%-28s %.1fs" % (self.label, time.time() - self.t))
        return False


def asset(*parts):
    p = os.path.join(ASSET_ROOT, *parts)
    if not os.path.exists(p):
        raise FileNotFoundError("missing asset file: %s" % p)
    return p


def collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def mesh_from_arrays(name, verts, faces, smooth=True):
    """verts (n,3) float, faces (m,k) int with constant k (3 or 4)."""
    verts = np.ascontiguousarray(verts, dtype=np.float32)
    faces = np.ascontiguousarray(faces, dtype=np.int32)
    k = faces.shape[1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    if me.validate(verbose=False):
        log("WARN mesh %s needed validation fixes" % name)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()
    return me


def grid_faces(ni, nj, keep=None):
    """Quad indices for an (ni, nj) vertex grid, wound so normals face +z when x~i and y~j."""
    idx = np.arange(ni * nj, dtype=np.int32).reshape(ni, nj)
    q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], axis=-1).reshape(-1, 4)
    if keep is not None:
        q = q[np.asarray(keep).reshape(-1)]
    return q


def add_float_attr(me, name, values):
    a = me.attributes.new(name, "FLOAT", "POINT")
    a.data.foreach_set("value", np.ascontiguousarray(values, dtype=np.float32).ravel())


def load_image(path, colorspace="sRGB"):
    """colorspace=None keeps Blender's default for the file type (linear for EXR/HDR)."""
    img = bpy.data.images.load(path, check_existing=True)
    if colorspace is not None:
        img.colorspace_settings.name = colorspace
    return img


class Nodes:
    """Thin wrapper to build node trees without a page of boilerplate per node."""

    def __init__(self, tree, clear=True):
        self.tree = tree
        if clear:
            tree.nodes.clear()

    def new(self, idname, **props):
        n = self.tree.nodes.new(idname)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, out_socket, in_socket):
        self.tree.links.new(out_socket, in_socket)

    def set(self, socket, value):
        if value is None:
            return
        if isinstance(value, bpy.types.NodeSocket):
            self.link(value, socket)
        else:
            socket.default_value = value

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        self.set(n.inputs[2], c)
        return n.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        n = self.new("ShaderNodeVectorMath", operation=op)
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        if scale is not None:
            self.set(n.inputs["Scale"], scale)
        return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs["Vector"]

    def mix_rgb(self, fac, a, b, blend="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend, clamp_factor=True)
        self.set(n.inputs[0], fac)
        self.set(n.inputs[6], a)
        self.set(n.inputs[7], b)
        return n.outputs[2]

    def mix_f(self, fac, a, b):
        n = self.new("ShaderNodeMix", data_type="FLOAT", clamp_factor=True)
        self.set(n.inputs[0], fac)
        self.set(n.inputs[2], a)
        self.set(n.inputs[3], b)
        return n.outputs[0]

    def smoothstep(self, v, a, b):
        n = self.new("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.set(n.inputs["Value"], v)
        n.inputs["From Min"].default_value = a
        n.inputs["From Max"].default_value = b
        return n.outputs["Result"]

    def separate_xyz(self, v):
        n = self.new("ShaderNodeSeparateXYZ")
        self.link(v, n.inputs[0])
        return n.outputs

    def combine_xyz(self, x, y, z):
        n = self.new("ShaderNodeCombineXYZ")
        self.set(n.inputs[0], x)
        self.set(n.inputs[1], y)
        self.set(n.inputs[2], z)
        return n.outputs[0]

    def mapping(self, vector, scale=(1, 1, 1), rotation=(0, 0, 0), location=(0, 0, 0)):
        n = self.new("ShaderNodeMapping")
        self.link(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Rotation"].default_value = rotation
        n.inputs["Location"].default_value = location
        return n.outputs["Vector"]

    def noise(self, vector, scale, detail=3.0, roughness=0.55, distortion=0.0):
        n = self.new("ShaderNodeTexNoise")
        self.link(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs[0]

    def image(self, path, vector, colorspace="sRGB", box=True, blend=0.3):
        n = self.new("ShaderNodeTexImage")
        n.image = load_image(path, colorspace)
        if box:
            n.projection = "BOX"
            n.projection_blend = blend
        self.link(vector, n.inputs["Vector"])
        return n.outputs["Color"]

    def value(self, v, label=None):
        n = self.new("ShaderNodeValue")
        n.outputs[0].default_value = v
        if label:
            n.name = label
            n.label = label
        return n.outputs[0]

    def attribute(self, name):
        n = self.new("ShaderNodeAttribute", attribute_name=name)
        return n.outputs["Fac"]


def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, Nodes(m.node_tree)
