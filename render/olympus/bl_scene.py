"""Builds the Olympus scene: terrain, sea, sky, haze, clouds, camera, render settings."""
import math

import bpy
import numpy as np
from mathutils import Vector

import world as W
from bl_util import Nodes, Timer, asset, collection, link, load_image, log, mesh_from_arrays, new_material

SUN_AZIMUTH = math.radians(-70.0)     # the low sun / dusk glow: out over the sea, clear of the mountain
BELT_DENSITY = 0.018                  # the cloud the camera climbs through: thin enough to see the fires 100 m off
STATE = {}                            # handles to things that change along the climb


# ============================================================================== sea
def build_sea():
    r = 70000.0
    verts = np.array([[-r, -r, W.SEA_Z], [r, -r, W.SEA_Z], [r, r, W.SEA_Z], [-r, r, W.SEA_Z]])
    obj = link(bpy.data.objects.new("sea", mesh_from_arrays("sea", verts, np.array([[0, 1, 2, 3]]), smooth=False)),
               collection("terrain"))
    mat, N = new_material("sea")
    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    P = N.new("ShaderNodeNewGeometry").outputs["Position"]
    swell = N.noise(P, 0.045, 2.0)
    chop = N.noise(P, 0.45, 3.0)
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 1.0
    N.link(N.math("ADD", N.math("MULTIPLY", swell, 0.9), N.math("MULTIPLY", chop, 0.12)), bump.inputs["Height"])
    bsdf.inputs["Base Color"].default_value = (0.010, 0.032, 0.048, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.07
    N.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    N.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    obj.data.materials.append(mat)
    return obj


# ============================================================================== sky
def _brightest_azimuth(path, sun):
    """World azimuth (radians, from +x towards +y) of the sun or of the horizon glow in an equirect image."""
    img = bpy.data.images.load(path, check_existing=False)
    w, h = 1024, 512
    img.scale(w, h)
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(h, w, 4)
    lum = 0.2126 * px[..., 0] + 0.7152 * px[..., 1] + 0.0722 * px[..., 2]
    if sun:
        r, c = np.unravel_index(np.argmax(lum), lum.shape)
        phi = ((c + 0.5) / w - 0.5) * 2.0 * math.pi
        elev = ((r + 0.5) / h - 0.5) * math.pi
    else:
        band = lum[int(h * 0.47):int(h * 0.62), :] ** 4          # just above the horizon
        wgt = band.sum(axis=0)
        ang = ((np.arange(w) + 0.5) / w - 0.5) * 2.0 * math.pi
        phi = math.atan2(float((wgt * np.sin(ang)).sum()), float((wgt * np.cos(ang)).sum()))
        elev = 0.0
    upper = px[h // 2 + 8:, :, :3]
    wts = np.cos((np.arange(h // 2 + 8, h) + 0.5) / h * math.pi - math.pi / 2)[:, None, None]
    if sun:                                                   # leave the sun disc out of the sky average
        cap = np.percentile(lum[h // 2 + 8:, :], 99.0)
        upper = np.minimum(upper, cap)
    mean_rgb = (upper * wts).sum(axis=(0, 1)) / (wts.sum() * w)
    # Cycles equirect lookup: u = 0.5 - atan2(dir.y, dir.x) / 2pi, so image column angle phi is azimuth -phi
    return -phi, elev, [float(v) for v in mean_rgb]


def build_world():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    N = Nodes(world.node_tree)
    out = N.new("ShaderNodeOutputWorld")
    bg = N.new("ShaderNodeBackground")
    coord = N.new("ShaderNodeTexCoord").outputs["Generated"]

    def env(path, rot_z):
        n = N.new("ShaderNodeTexEnvironment")
        n.image = load_image(path, None)
        N.link(N.mapping(coord, rotation=(0.0, 0.0, rot_z)), n.inputs["Vector"])
        return n.outputs["Color"]

    dawn_path = asset("sky", "syferfontein_6d_clear_puresky.exr")
    dusk_path = asset("sky", "qwantani_dusk_2_puresky.exr")
    az, el, mean_dawn = _brightest_azimuth(dawn_path, sun=True)
    log("dawn sky: sun at azimuth %.1f deg, elevation %.1f deg, sky mean rgb %s" % (math.degrees(az), math.degrees(el), [round(v, 3) for v in mean_dawn]))
    dawn = env(dawn_path, az - SUN_AZIMUTH)                      # rotating the lookup by r turns the sky by -r
    az2, _, mean_dusk = _brightest_azimuth(dusk_path, sun=False)
    log("dusk sky: glow at azimuth %.1f deg, sky mean rgb %s" % (math.degrees(az2), [round(v, 3) for v in mean_dusk]))
    STATE["sky_mean"] = (np.array(mean_dawn), np.array(mean_dusk))
    dusk = env(dusk_path, az2 - SUN_AZIMUTH)
    stars = env(asset("sky", "starmap_2020_4k.exr"), 0.9)

    def gain(col, name, v):
        return N.mix_rgb(1.0, col, N.combine_xyz(*(N.value(v, name),) * 3), blend="MULTIPLY")

    dawn = gain(dawn, "dawn_gain", 1.0)
    dusk = gain(dusk, "dusk_gain", 1.0)
    # the star map gives the Milky Way; on top of it, small sharp stars that hold up at any resolution
    vor = N.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 150.0
    N.link(N.mapping(coord, rotation=(0.3, 0.2, 0.9)), vor.inputs["Vector"])
    dot = N.math("SUBTRACT", 1.0, N.smoothstep(vor.outputs["Distance"], 0.015, 0.085))
    mag = N.math("POWER", N.separate_xyz(vor.outputs["Color"])[0], 16.0)
    tint = N.mix_rgb(N.separate_xyz(vor.outputs["Color"])[1], (1.0, 0.86, 0.72, 1.0), (0.78, 0.86, 1.0, 1.0))
    points = N.mix_rgb(1.0, tint, N.combine_xyz(*(N.math("MULTIPLY", N.math("MULTIPLY", dot, mag), 7.0),) * 3), blend="MULTIPLY")
    stars = N.mix_rgb(1.0, N.mix_rgb(1.0, stars, (0.5, 0.5, 0.5, 1.0), blend="MULTIPLY"), points, blend="ADD")
    stars = gain(stars, "star_gain", 0.0)
    sky = N.mix_rgb(N.value(0.0, "sky_mix"), dawn, dusk)
    sky = N.mix_rgb(1.0, sky, stars, blend="ADD")
    N.link(sky, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    N.link(bg.outputs["Background"], out.inputs["Surface"])
    STATE["world"] = world
    STATE["sun_elevation"] = el
    build_lamps()
    return world


def _aim(obj, azimuth, elevation):
    """Point a sun lamp so that its light arrives from the given compass direction and height."""
    to_light = Vector((math.cos(elevation) * math.cos(azimuth), math.cos(elevation) * math.sin(azimuth), math.sin(elevation)))
    obj.rotation_euler = to_light.to_track_quat("Z", "Y").to_euler()        # a lamp shines along its own -Z


def build_lamps():
    """The key light. Below the cloud it is the morning sun; above the cloud it is the last red light of
    evening, which fades as the stars come out; at the top a cold moon takes over. All three stand out
    over the sea on the open side, so the stair is always lit from the side and its shapes read."""
    coll = collection("atmosphere")
    for name, angle in (("sun", 1.6), ("moon", 1.2)):
        data = bpy.data.lights.new(name, "SUN")
        data.angle = math.radians(angle)
        data.energy = 0.0
        STATE[name] = link(bpy.data.objects.new(name, data), coll)
    _aim(STATE["sun"], SUN_AZIMUTH, math.radians(15.0))
    STATE["sun"].data.color = (1.0, 0.78, 0.55)
    STATE["moon"].data.color = (0.62, 0.74, 1.0)
    _aim(STATE["moon"], math.radians(-52.0), math.radians(34.0))
    STATE["sun_phase"] = "morning"


def _set_world(name, v):
    _assign(STATE["world"].node_tree.nodes[name].outputs[0], "default_value", v)


# ============================================================================== volumes
def _volume_material(name, density, anisotropy, color=(1.0, 1.0, 1.0, 1.0)):
    """Homogeneous scattering medium (haze)."""
    mat, N = new_material(name)
    out = N.new("ShaderNodeOutputMaterial")
    sc = N.new("ShaderNodeVolumeScatter")
    sc.inputs["Color"].default_value = color
    sc.inputs["Density"].default_value = density
    sc.inputs["Anisotropy"].default_value = anisotropy
    N.link(sc.outputs["Volume"], out.inputs["Volume"])
    return mat


def _cloud_material(name, density):
    """Cloud shader for a density grid: scattering plus a little ambient emission proportional to density.
    The render traces no light bounces inside volumes (they cost more than everything else in the scene put
    together), so the emission stands in for the light a real cloud passes around inside itself.
    The shader reads the grid and nothing else: any procedural texture here would be evaluated at every
    step of every ray through the cloud. The ragged detail is put into the grid itself when it is built."""
    mat, N = new_material(name)
    out = N.new("ShaderNodeOutputMaterial")
    grid = N.new("ShaderNodeVolumeInfo").outputs["Density"]
    dens = N.math("MULTIPLY", grid, density)
    sc = N.new("ShaderNodeVolumeScatter")
    sc.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    sc.inputs["Anisotropy"].default_value = 0.6
    N.link(dens, sc.inputs["Density"])
    em = N.new("ShaderNodeEmission")
    em.name = "glow"
    N.link(N.math("MULTIPLY", dens, N.value(0.0, "glow_gain")), em.inputs["Strength"])      # set once, in build_clouds
    add = N.new("ShaderNodeAddShader")
    N.link(sc.outputs["Volume"], add.inputs[0])
    N.link(em.outputs["Emission"], add.inputs[1])
    N.link(add.outputs["Shader"], out.inputs["Volume"])
    return mat


def _cloud_volume(name, shell, voxel, band, wisp, wisp_scale, mat, coll):
    """Turns a closed mesh into a soft-edged density grid (OpenVDB) and frays its edges."""
    link(shell, coll)
    shell.hide_render = True
    vol = link(bpy.data.objects.new(name, bpy.data.volumes.new(name)), coll)
    m = vol.modifiers.new("from_mesh", "MESH_TO_VOLUME")
    m.object = shell
    m.resolution_mode = "VOXEL_SIZE"
    m.voxel_size = voxel
    m.interior_band_width = band
    m.density = 1.0
    tex = bpy.data.textures.new(name + "_wisps", "CLOUDS")
    tex.noise_scale = wisp_scale
    tex.noise_depth = 3
    tex.cloud_type = "COLOR"
    d = vol.modifiers.new("wisps", "VOLUME_DISPLACE")
    d.texture = tex
    d.texture_map_mode = "GLOBAL"
    d.strength = wisp
    vol.data.materials.append(mat)
    return vol


def _box(name, x0, x1, y0, y1, z0, z1):
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])
    f = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    return bpy.data.objects.new(name, mesh_from_arrays(name, v, f, smooth=False))


def build_haze():
    coll = collection("atmosphere")
    e = 14000.0
    low = link(_box("haze_low", -e, e, -e, e, -80.0, W.CLOUD_Z0 - 4.0), coll)
    low.data.materials.append(_volume_material("haze_low", 0.00050, 0.55, (1.0, 0.97, 0.93, 1.0)))
    high = link(_box("haze_high", -e, e, -e, e, W.CLOUD_Z1 + 4.0, 2200.0), coll)
    high.data.materials.append(_volume_material("haze_high", 0.00010, 0.5, (0.94, 0.96, 1.0, 1.0)))
    return low, high


def _billow(x, y, seed):
    out = 0.0
    for i, (scale, amp) in enumerate(((190.0, 1.0), (75.0, 0.5), (27.0, 0.22))):
        out = out + amp * (1.0 - np.abs(W.perlin(x / scale, y / scale, seed + i))) ** 2
    return out / 1.72


def _slab_mesh(name, xs, ys, top, bottom, include):
    """Closed mesh between two height fields over the cells flagged in `include` (ni-1, nj-1)."""
    ni, nj = len(xs), len(ys)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    n = ni * nj
    verts = np.concatenate([np.stack([X, Y, top], -1).reshape(-1, 3), np.stack([X, Y, bottom], -1).reshape(-1, 3)])
    T = np.arange(n, dtype=np.int32).reshape(ni, nj)
    B = T + n
    inc = np.zeros((ni + 1, nj + 1), dtype=bool)
    inc[1:-1, 1:-1] = include
    c = inc[1:-1, 1:-1]
    i, j = np.nonzero(c)
    faces = [np.stack([T[i, j], T[i + 1, j], T[i + 1, j + 1], T[i, j + 1]], -1),
             np.stack([B[i, j], B[i, j + 1], B[i + 1, j + 1], B[i + 1, j]], -1)]
    for mask, quad in (
        (c & ~inc[:-2, 1:-1], lambda a, b: [T[a, b], T[a, b + 1], B[a, b + 1], B[a, b]]),                  # -x wall
        (c & ~inc[2:, 1:-1], lambda a, b: [T[a + 1, b + 1], T[a + 1, b], B[a + 1, b], B[a + 1, b + 1]]),     # +x wall
        (c & ~inc[1:-1, :-2], lambda a, b: [T[a + 1, b], T[a, b], B[a, b], B[a + 1, b]]),                    # -y wall
        (c & ~inc[1:-1, 2:], lambda a, b: [T[a, b + 1], T[a + 1, b + 1], B[a + 1, b + 1], B[a, b + 1]]),     # +y wall
    ):
        a, b = np.nonzero(mask)
        if len(a):
            faces.append(np.stack(quad(a, b), -1))
    return mesh_from_arrays(name, verts, np.concatenate(faces))


def _blur(a, sigma):
    r = int(3 * sigma) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode="edge"), k, mode="valid"), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode="edge"), k, mode="valid"), 1, a)


def build_clouds():
    coll = collection("atmosphere")
    z0, z1 = W.CLOUD_Z0, W.CLOUD_Z1
    # --- the belt that wraps the mountain; the camera flies through it
    step = 10.0
    xs = np.arange(-500.0, 3400.0 + 1, step)
    ys = np.arange(-1700.0, 2600.0 + 1, step)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    H = W.height(X, Y, detail=False)
    f = _blur((H > z0 + 5.0).astype(np.float64), 110.0 / step)
    f = f + 0.16 * W.fbm(X / 230.0, Y / 230.0, 3, W.SEED + 40)        # ragged, with gaps
    f = f + 0.5 * np.exp(-0.5 * ((X - 530.0) / 60.0) ** 2 - 0.5 * (Y / 70.0) ** 2)   # solid where the route passes through
    thick = W.smoothstep(f, 0.16, 0.36)
    bill = _billow(X, Y, W.SEED + 41)
    bottom = z0 + 9.0 * (_billow(X + 500.0, Y - 300.0, W.SEED + 44) - 0.5) + (1.0 - thick) * 18.0
    top = np.maximum(z0 + (z1 - z0) * thick ** 0.6 + 16.0 * (bill - 0.45) * thick, bottom + 3.0)
    cell = (thick[:-1, :-1] + thick[1:, :-1] + thick[1:, 1:] + thick[:-1, 1:]) * 0.25 > 0.04
    shell = bpy.data.objects.new("cloud_belt_shell", _slab_mesh("cloud_belt_shell", xs, ys, top, bottom, cell))
    belt = _cloud_volume("cloud_belt", shell, 4.0, 22.0, 26.0, 60.0, _cloud_material("cloud", BELT_DENSITY), coll)
    log("clouds: belt %d cells" % int(cell.sum()))
    # --- the cloud sea that fills the lowlands once the camera is above the belt
    step = 45.0
    xs = np.arange(-9500.0, 11500.0 + 1, step)
    ys = np.arange(-11500.0, 9500.0 + 1, step)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    bill = _billow(X * 0.6, Y * 0.6, W.SEED + 42) * 0.7 + 0.3 * _billow(X * 2.0, Y * 2.0, W.SEED + 43)
    top = 250.0 + 24.0 * (bill - 0.45)
    bottom = np.full_like(top, 205.0)
    # leave a gap where the route climbs through the belt, so the camera is only ever inside the thinner belt cloud
    away = np.hypot(X - np.clip(X, 330.0, 800.0), Y) + 90.0 * W.fbm(X / 300.0, Y / 300.0, 2, W.SEED + 45) > 330.0
    keep = away[:-1, :-1] & away[1:, :-1] & away[1:, 1:] & away[:-1, 1:]
    shell = bpy.data.objects.new("cloud_sea_shell", _slab_mesh("cloud_sea_shell", xs, ys, top, bottom, keep))
    sea = _cloud_volume("cloud_sea", shell, 14.0, 34.0, 40.0, 150.0, _cloud_material("cloud_sea", 0.10), coll)
    STATE["cloud_sea"] = sea
    # The glow stands in for light scattered many times inside the cloud. It is fixed here and never
    # animated: changing a material between frames makes Cycles rebuild its acceleration structure.
    mean_dawn, mean_dusk = STATE["sky_mean"]
    warm = 0.6 * mean_dawn + 0.5 * np.array([0.90, 0.62, 0.42])           # the belt catches the morning sun from the side
    for obj, rgb, gain in ((belt, warm, 0.34), (sea, mean_dusk * 0.62, 0.75)):
        nodes = obj.data.materials[0].node_tree.nodes
        nodes["glow"].inputs["Color"].default_value = (float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
        nodes["glow_gain"].outputs[0].default_value = gain
    return belt, sea


# ============================================================================== camera + state
def build_camera():
    scene = bpy.context.scene
    data = bpy.data.cameras.new("camera")
    data.lens = 26.0
    data.sensor_width = 36.0
    data.clip_start = 0.2
    data.clip_end = 120000.0
    cam = link(bpy.data.objects.new("camera", data))
    scene.camera = cam
    STATE["camera"] = cam
    return cam


def _assign(obj, attr, value):
    """Write a property only when it differs: every write tags the scene as changed, and a changed
    scene makes Cycles rebuild its acceleration structure for the next frame."""
    if getattr(obj, attr) != value:
        setattr(obj, attr, value)


def sky_state(u):
    """Light and exposure as numbers, for progress u. Kept apart from Blender so it can be checked and plotted."""
    above = float(W.smoothstep(u, 0.385, 0.455))                 # the sky changes while the camera is inside the cloud
    night = float(W.smoothstep(u, 0.62, 0.92))
    dusk_gain = 1.0 - 0.60 * night
    mean_dawn, mean_dusk = STATE["sky_mean"]
    lum = np.array([0.2126, 0.7152, 0.0722])
    # exposure: keep the sky around a fixed display level in each half, then let night fall
    ev_dawn = math.log2(0.30 / max(float(mean_dawn @ lum), 1e-6)) - 0.35      # the morning sun adds a lot on top of the sky
    ev_dusk = math.log2(0.30 / max(float(mean_dusk @ lum), 1e-6))
    sky_dusk = float(mean_dusk @ lum)
    morning = 1.0 - float(W.smoothstep(u, 0.36, 0.41))
    evening = float(W.smoothstep(u, 0.43, 0.48)) * (1.0 - float(W.smoothstep(u, 0.60, 0.80)))
    return {
        "above": above, "night": night, "dusk_gain": dusk_gain,
        "exposure": ev_dawn * (1.0 - above) + ev_dusk * above + 0.9 * night,
        "sun_phase": "morning" if u < 0.42 else "evening",
        # morning: warm white, about three times the sky on a surface that faces it.
        # evening: deep orange; given relative to the much brighter dusk sky so the exposure treats it alike.
        "sun_energy": 4.2 * morning + 7.5 * sky_dusk * evening,
        "sun_color": (1.0, 0.78, 0.55) if u < 0.42 else (1.0, 0.36, 0.14),
        "moon_energy": 3.0 * sky_dusk * dusk_gain * night,
        "star_gain": 7.0 * night,
    }


def animate_camera(n_frames, shutter=0.5):
    """Keyframe the camera along the whole climb, one key per video frame. With real keys the renderer knows
    how the camera moves during each exposure and blurs accordingly, which is what makes 30 frames a second
    read as motion rather than as a slide show. Scene frame k is progress k / (n_frames - 1)."""
    scene = bpy.context.scene
    cam = STATE["camera"]
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    st = W.camera_state(np.linspace(0.0, 1.0, n_frames))
    prev = None
    for k in range(n_frames):
        cam.location = [float(v) for v in st["pos"][k]]
        q = Vector([float(v) for v in st["fwd"][k]]).to_track_quat("-Z", "Y")
        e = q.to_euler("XYZ") if prev is None else q.to_euler("XYZ", prev)
        cam.rotation_euler = e
        prev = e.copy()
        cam.keyframe_insert("location", frame=k)
        cam.keyframe_insert("rotation_euler", frame=k)
    scene.frame_start = 0
    scene.frame_end = n_frames - 1
    scene.render.use_motion_blur = shutter > 0.0
    scene.render.motion_blur_shutter = max(shutter, 0.01)
    scene.cycles.motion_blur_position = "CENTER"
    scene.cycles.use_animated_seed = True       # fresh noise each frame: left-over grain flickers faintly instead of sitting on the picture like dirt
    STATE["camera_frames"] = n_frames
    log("camera: %d keys, shutter %.2f" % (n_frames, shutter))


def animate_all_for_blend(n_frames, shutter=0.0):
    """Bake camera, sky, sun, moon, exposure, and cloud_sea visibility into Blender keyframes for standalone rendering."""
    scene = bpy.context.scene
    animate_camera(n_frames, shutter=shutter)
    scene.render.fps = 30
    scene.render.filepath = "//f#####"
    world_nodes = STATE["world"].node_tree.nodes
    sun, moon, cloud_sea = STATE["sun"], STATE["moon"], STATE["cloud_sea"]
    for k in range(n_frames):
        u = k / (n_frames - 1)
        sk = sky_state(u)
        for nm, val in (("sky_mix", sk["above"]), ("dusk_gain", sk["dusk_gain"]), ("star_gain", sk["star_gain"])):
            sock = world_nodes[nm].outputs[0]
            sock.default_value = val
            sock.keyframe_insert("default_value", frame=k)
        scene.view_settings.exposure = sk["exposure"]
        scene.view_settings.keyframe_insert("exposure", frame=k)
        _aim(sun, SUN_AZIMUTH, math.radians(15.0 if sk["sun_phase"] == "morning" else 5.5))
        sun.keyframe_insert("rotation_euler", frame=k)
        sun.data.color = sk["sun_color"]
        sun.data.keyframe_insert("color", frame=k)
        sun.data.energy = sk["sun_energy"]
        sun.data.keyframe_insert("energy", frame=k)
        moon.data.energy = sk["moon_energy"]
        moon.data.keyframe_insert("energy", frame=k)
        cloud_sea.hide_render = u < 0.40
        cloud_sea.keyframe_insert("hide_render", frame=k)
    scene.frame_set(0)
    log("blend export: keyframed all %d frames (camera + sky + sun + moon + exposure + cloud_sea)" % n_frames)


def apply_state(u, mode="lean"):
    """Everything that depends on progress u: camera, sky, key light, exposure, which cloud layer is live.
    Only values that really change are written, and no material is touched, so between two frames of the
    climb Cycles has nothing to rebuild. mode "camera" moves the camera and nothing else; mode "sky"
    leaves the camera to its keyframes (see animate_camera)."""
    st = W.camera_state(u)
    cam = STATE["camera"]
    if mode != "sky":
        cam.location = [float(v) for v in st["pos"]]
        cam.rotation_euler = Vector([float(v) for v in st["fwd"]]).to_track_quat("-Z", "Y").to_euler()
    st["exposure"] = bpy.context.scene.view_settings.exposure
    if mode == "camera":
        return st
    k = sky_state(u)
    _set_world("sky_mix", k["above"])
    _set_world("dusk_gain", k["dusk_gain"])
    _set_world("star_gain", k["star_gain"])
    _assign(bpy.context.scene.view_settings, "exposure", k["exposure"])
    sun, moon = STATE["sun"], STATE["moon"]
    if STATE["sun_phase"] != k["sun_phase"]:                     # swapped while the camera is deep in the cloud
        _aim(sun, SUN_AZIMUTH, math.radians(15.0 if k["sun_phase"] == "morning" else 5.5))
        sun.data.color = k["sun_color"]
        STATE["sun_phase"] = k["sun_phase"]
    _assign(sun.data, "energy", k["sun_energy"])
    _assign(moon.data, "energy", k["moon_energy"])
    _assign(STATE["cloud_sea"], "hide_render", u < 0.40)
    st["exposure"] = k["exposure"]
    return st


def set_devices(kind="CUDA", limit=None):
    """Switch the render devices. Persistent render data is dropped first so the next render starts a new session."""
    scene = bpy.context.scene
    scene.render.use_persistent_data = False
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = kind
    prefs.refresh_devices()
    used = []
    for d in prefs.devices:
        d.use = d.type == kind and (limit is None or len(used) < limit)
        if d.use:
            used.append(d.name)
    if not used:
        raise RuntimeError("no %s device visible to Cycles" % kind)
    scene.render.use_persistent_data = True
    return used


# ============================================================================== render settings
def _use_devices(kind):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = kind
    prefs.refresh_devices()
    used = []
    for d in prefs.devices:
        d.use = d.type == kind
        if d.use:
            used.append(d.name)
    return used


def setup_render(width, height, samples, backend="OPTIX"):
    scene = bpy.context.scene
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x = width
    r.resolution_y = height
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
    r.use_persistent_data = True
    if backend == "CPU":
        used = ["CPU-export"]
    else:
        used = _use_devices(backend)
        if not used and backend != "CUDA":
            log("WARN no %s device; falling back to CUDA" % backend)
            backend = "CUDA"
            used = _use_devices(backend)
        if not used:
            raise RuntimeError("no GPU device visible to Cycles")
    STATE["backend"] = backend
    c = scene.cycles
    c.device = "GPU"
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.05
    c.adaptive_min_samples = min(24, samples)
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_use_gpu = True
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    # Measured on this scene (job p1): light bouncing inside volumes was 30-60% of the render time, the
    # step size through the clouds another 20-40% with no visible change, deep surface bounces 15%.
    c.max_bounces = 4
    c.diffuse_bounces = 2
    c.glossy_bounces = 2
    c.transmission_bounces = 2
    c.volume_bounces = 0
    c.volume_step_rate = 4.0
    c.volume_max_steps = 96
    c.transparent_max_bounces = 8
    c.sample_clamp_indirect = 10.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = "AgX - Medium High Contrast"
    except TypeError as e:
        log("WARN look not set: %s" % e)
    setup_glare()
    log("render: %dx%d, %d spp, %s on %s, look %s" % (width, height, samples, backend, used, vs.look))


def setup_glare():
    """Soft bloom around the fires, the gold and the sun, added after rendering."""
    scene = bpy.context.scene
    try:
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        rl = tree.nodes.new("CompositorNodeRLayers")
        glare = tree.nodes.new("CompositorNodeGlare")
        comp = tree.nodes.new("CompositorNodeComposite")
        kinds = [e.identifier for e in glare.bl_rna.properties["glare_type"].enum_items]
        glare.glare_type = "BLOOM" if "BLOOM" in kinds else "FOG_GLOW"
        for name, value in (("Threshold", 1.6), ("Strength", 0.55), ("Size", 0.55), ("Smoothness", 0.4)):
            if name in glare.inputs:
                glare.inputs[name].default_value = value
        for prop, value in (("threshold", 1.6), ("mix", -0.55), ("size", 7), ("quality", "HIGH")):
            if prop in glare.bl_rna.properties and not glare.bl_rna.properties[prop].is_readonly:
                try:
                    setattr(glare, prop, value)
                except Exception:  # noqa: BLE001
                    pass
        tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
        scene.render.use_compositing = True
        log("glare: %s, inputs %s" % (glare.glare_type, [i.name for i in glare.inputs]))
    except Exception as e:  # noqa: BLE001
        scene.use_nodes = False
        log("WARN glare disabled: %r" % (e,))


def freeze_scene():
    """Make the scene cheap to re-send to the renderer between frames.

    Cycles re-exports, and rebuilds the ray-tracing structure for, every mesh that only one object uses,
    on every frame, even when nothing but the camera moved (it bakes the object's position into such a
    mesh, then cannot tell whether the mesh is still current). Measured here: 10-12 s per frame.
    A mesh with two users is treated as an instance and left alone. So: modifiers and curves are baked
    into plain meshes, and every one-off mesh gets a second, tiny, far-away user that no camera ray,
    bounce or volume ever meets."""
    dg = bpy.context.evaluated_depsgraph_get()
    baked = curves = 0
    for obj in list(bpy.data.objects):
        if obj.hide_render or any(c.hide_render for c in obj.users_collection):
            continue
        if obj.type == "MESH" and len(obj.modifiers):
            me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
            old = obj.data
            obj.modifiers.clear()
            obj.data = me
            if old.users == 0:
                bpy.data.meshes.remove(old)
            baked += 1
        elif obj.type in ("CURVE", "FONT"):
            me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
            new = bpy.data.objects.new(obj.name + "_mesh", me)
            new.matrix_world = obj.matrix_world.copy()
            for c in obj.users_collection:
                c.objects.link(new)
            bpy.data.objects.remove(obj)
            curves += 1
    seen = {}
    for obj in bpy.data.objects:
        if obj.type == "MESH" and not obj.hide_render and not any(c.hide_render for c in obj.users_collection):
            seen.setdefault(obj.data.name, []).append(obj)
    coll = collection("twins")
    twins = 0
    for objs in seen.values():
        if len(objs) != 1:
            continue
        twin = bpy.data.objects.new(objs[0].name + "_twin", objs[0].data)
        twin.location = (0.0, 0.0, -6000.0)
        twin.scale = (1e-4, 1e-4, 1e-4)
        for attr in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
            setattr(twin, attr, False)
        twin.visible_shadow = True                        # an object no ray type can see is not exported at all
        coll.objects.link(twin)
        twins += 1
    log("freeze: %d modifier stacks and %d curves baked, %d meshes given a second user" % (baked, curves, twins))


def build_all(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with Timer("world"):
        build_world()
    import bl_terrain
    bl_terrain.build_terrain(job)
    build_sea()
    with Timer("haze"):
        build_haze()
    with Timer("clouds"):
        build_clouds()
    if "props" in job["asset_groups"]:
        import bl_props
        STATE["camera_gap"] = bl_props.build_props()
    if "rocks" in job["asset_groups"]:
        import bl_assets
        STATE["rocks"] = bl_assets.scatter_rocks()
        if job.get("cliffs", False) and "props" in job["asset_groups"]:      # off: the scans read as dark blobs (job m5)
            STATE["cliffs"] = bl_assets.scatter_cliffs()
    if "plants" in job["asset_groups"]:
        import bl_assets
        STATE["plants"] = bl_assets.scatter_plants()
    build_camera()
    if job.get("freeze", True):
        with Timer("freeze"):
            freeze_scene()
    setup_render(job["width"], job["height"], job["samples"], job.get("backend", "OPTIX"))
    for k, v in job.get("cycles", {}).items():            # per-job overrides, e.g. for a quality comparison
        setattr(bpy.context.scene.cycles, k, v)
