"""Kaggle GPU smoke test for the Olympus render pipeline.

Checks, in order: which GPU the session got, whether Blender installs and runs
headless, whether Cycles can render on the GPU with OptiX and with CUDA (timed,
with GPU load sampled from nvidia-smi while it renders), whether ffmpeg has the
encoders we need, and whether Poly Haven is reachable for assets.
Writes /kaggle/working/smoke_report.json plus the test frames.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

BLENDER_VERSION = "4.5.16"
BLENDER_URL = "https://download.blender.org/release/Blender4.5/blender-4.5.16-linux-x64.tar.xz"
BLENDER_SHA256 = "23432b064977908beb1ab4b7f32f024e7331105c875c187dce002aff84b10c11"
WORK = "/kaggle/working" if os.path.isdir("/kaggle/working") else os.path.abspath("smoke_out")
TMP = "/tmp/olympus"
os.makedirs(WORK, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

report = {"blender_version_pinned": BLENDER_VERSION}


def sh(cmd, timeout=600):
    try:
        p = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, text=True, errors="replace")
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired as e:
        return 124, "TIMEOUT after %ss\n%s" % (timeout, (e.stdout or ""))


def step(name):
    print("\n===== %s =====" % name, flush=True)


class GpuSampler(threading.Thread):
    """Polls nvidia-smi once a second and keeps the peak load per GPU."""

    def __init__(self):
        super().__init__(daemon=True)
        self._stop_evt = threading.Event()
        self.peak = {}

    def run(self):
        q = "nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader,nounits"
        while not self._stop_evt.is_set():
            rc, out = sh(q, 20)
            if rc == 0:
                for line in out.strip().splitlines():
                    parts = [x.strip() for x in line.split(",")]
                    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
                        continue
                    p = self.peak.setdefault(parts[0], {"util_pct": 0, "mem_mib": 0})
                    p["util_pct"] = max(p["util_pct"], int(parts[1]))
                    p["mem_mib"] = max(p["mem_mib"], int(parts[2]))
            self._stop_evt.wait(1.0)

    def finish(self):
        self._stop_evt.set()
        self.join(timeout=30)
        return self.peak


# ---------------------------------------------------------------- 1. machine
step("machine")
rc, out = sh("nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader")
print(out)
report["gpus"] = [l.strip() for l in out.strip().splitlines()] if rc == 0 else []
report["nvidia_smi_ok"] = rc == 0
rc, out = sh("nproc; free -g | sed -n 2p; df -h %s /tmp | tail -n +2" % WORK)
print(out)
report["cpu_ram_disk"] = out.strip().splitlines()

# ---------------------------------------------------------------- 2. blender
step("blender download + verify")
tarball = os.path.join(TMP, os.path.basename(BLENDER_URL))
t0 = time.time()
try:
    if not os.path.exists(tarball):
        urllib.request.urlretrieve(BLENDER_URL, tarball)
    h = hashlib.sha256()
    with open(tarball, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    report["blender_sha256_ok"] = h.hexdigest() == BLENDER_SHA256
    report["blender_download_s"] = round(time.time() - t0, 1)
except Exception as e:  # noqa: BLE001
    report["blender_sha256_ok"] = False
    report["blender_download_error"] = repr(e)
print(json.dumps({k: v for k, v in report.items() if k.startswith("blender_")}))

blender = None
if report.get("blender_sha256_ok"):
    t0 = time.time()
    rc, out = sh("tar -xJf %s -C %s" % (tarball, TMP), 900)
    report["blender_extract_rc"] = rc
    report["blender_extract_s"] = round(time.time() - t0, 1)
    cand = os.path.join(TMP, "blender-%s-linux-x64" % BLENDER_VERSION, "blender")
    if rc == 0 and os.path.exists(cand):
        blender = cand
    else:
        print(out[-2000:])

if blender:
    step("blender shared libraries")
    rc, out = sh("ldd %s | grep 'not found' || true" % blender)
    missing = [l.strip() for l in out.strip().splitlines() if l.strip()]
    report["missing_libs_before"] = missing
    print("missing:", missing)
    if missing:
        rc, out = sh("apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "
                     "libxrender1 libxxf86vm1 libxfixes3 libxi6 libxkbcommon0 libsm6 libice6 libgl1 libegl1", 900)
        report["apt_install_rc"] = rc
        print(out[-1500:])
        rc, out = sh("ldd %s | grep 'not found' || true" % blender)
        report["missing_libs_after"] = [l.strip() for l in out.strip().splitlines() if l.strip()]
    rc, out = sh("%s -b --version" % blender, 120)
    report["blender_runs"] = rc == 0
    report["blender_version_line"] = out.strip().splitlines()[0] if out.strip() else ""
    print(out[:400])

# ---------------------------------------------------------------- 3. cycles
BLENDER_SCENE = r'''
import bpy, sys, time, json, os, math
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out_dir, backend = argv[0], argv[1]
rep = {"backend": backend, "blender": bpy.app.version_string, "ok": False}

def done():
    print("SMOKE_BLENDER_JSON " + json.dumps(rep), flush=True)
    sys.exit(0)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"

try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = backend
    prefs.refresh_devices()
    devs = list(prefs.devices)
except Exception as e:
    rep["error"] = "device setup: %r" % (e,)
    done()
rep["all_devices"] = [{"name": d.name, "type": d.type} for d in devs]
gpus = [d for d in devs if d.type == backend]
for d in devs:
    d.use = d.type == backend
rep["gpu_devices_enabled"] = [d.name for d in gpus]
if not gpus:
    rep["error"] = "no %s device visible to Cycles" % backend
    done()

def principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

# ground: displaced, noise-coloured
bpy.ops.mesh.primitive_plane_add(size=80)
ground = bpy.context.active_object
sub = ground.modifiers.new("sub", "SUBSURF")
sub.subdivision_type = "SIMPLE"; sub.levels = 7; sub.render_levels = 7
tex = bpy.data.textures.new("clouds", "CLOUDS"); tex.noise_scale = 5.0
disp = ground.modifiers.new("disp", "DISPLACE"); disp.texture = tex; disp.strength = 0.9
m, n, l, bsdf = principled("ground")
noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 3.0; noise.inputs["Detail"].default_value = 10.0
ramp = n.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.10, 0.07, 0.04, 1); ramp.color_ramp.elements[1].color = (0.42, 0.36, 0.24, 1)
bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.6
l.new(noise.outputs["Fac"], ramp.inputs["Fac"]); l.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
l.new(noise.outputs["Fac"], bump.inputs["Height"]); l.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
bsdf.inputs["Roughness"].default_value = 0.9
ground.data.materials.append(m)

# marble columns
m, n, l, bsdf = principled("marble")
noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 2.2; noise.inputs["Detail"].default_value = 12.0
noise.inputs["Distortion"].default_value = 1.6
ramp = n.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.86, 0.84, 0.80, 1)
ramp.color_ramp.elements[1].position = 0.62; ramp.color_ramp.elements[1].color = (0.42, 0.40, 0.40, 1)
l.new(noise.outputs["Fac"], ramp.inputs["Fac"]); l.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.32
for i in range(6):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.55, depth=6.0, location=(-7.5 + 3.0 * i, 0.0, 3.4))
    col = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    col.data.materials.append(m)

# gold sphere
m, n, l, bsdf = principled("gold")
bsdf.inputs["Base Color"].default_value = (0.83, 0.62, 0.22, 1)
bsdf.inputs["Metallic"].default_value = 1.0; bsdf.inputs["Roughness"].default_value = 0.22
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1.1, location=(0.0, -4.5, 1.9))
bpy.ops.object.shade_smooth()
bpy.context.active_object.data.materials.append(m)

# physical sky
world = bpy.data.worlds.new("sky"); scene.world = world; world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
sky = wn.new("ShaderNodeTexSky"); sky.sky_type = "NISHITA"
sky.sun_elevation = math.radians(14); sky.sun_rotation = math.radians(215)
wl.new(sky.outputs["Color"], wn["Background"].inputs["Color"])
wn["Background"].inputs["Strength"].default_value = 0.22

cam_data = bpy.data.cameras.new("cam"); cam_data.lens = 28
cam = bpy.data.objects.new("cam", cam_data); scene.collection.objects.link(cam); scene.camera = cam

def aim(pos, target):
    cam.location = pos
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()

scene.render.resolution_x = 1920; scene.render.resolution_y = 1080; scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.use_persistent_data = True
c = scene.cycles
c.device = "GPU"; c.samples = 128; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02
c.use_denoising = True
try:
    c.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
    if backend != "OPTIX":
        c.denoising_use_gpu = True
except Exception as e:
    rep["denoiser_note"] = repr(e)
rep["denoiser"] = c.denoiser

frames = []
for i in range(3):
    aim((-3.0 + 3.0 * i, -15.0, 3.2 + 0.6 * i), (0.0, 0.0, 3.0))
    path = os.path.join(out_dir, "smoke_%s_%d.png" % (backend.lower(), i))
    if os.path.exists(path):
        os.remove(path)
    scene.render.filepath = path
    t0 = time.time()
    err = None
    try:
        bpy.ops.render.render(write_still=True)
    except Exception as e:
        err = repr(e)
    dt = time.time() - t0
    luma = None
    if os.path.exists(path):
        img = bpy.data.images.load(path)
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        luma = float(px.reshape(-1, 4)[:, :3].mean())
        bpy.data.images.remove(img)
    ok = err is None and luma is not None and luma > 0.02
    frames.append({"frame": i, "seconds": round(dt, 2), "mean_rgb": None if luma is None else round(luma, 4),
                   "ok": ok, "error": err})
    print("SMOKE_FRAME %s %d %.2fs ok=%s" % (backend, i, dt, ok), flush=True)
    if not ok:
        break
rep["frames"] = frames
rep["ok"] = len(frames) == 3 and all(f["ok"] for f in frames)
done()
'''

report["cycles"] = {}
if blender and report.get("blender_runs"):
    scene_py = os.path.join(TMP, "smoke_scene.py")
    with open(scene_py, "w") as f:
        f.write(BLENDER_SCENE)
    for backend in ("OPTIX", "CUDA"):
        step("cycles render on %s" % backend)
        sampler = GpuSampler()
        sampler.start()
        t0 = time.time()
        rc, out = sh("%s -b --factory-startup --python %s -- %s %s" % (blender, scene_py, WORK, backend), 1200)
        wall = round(time.time() - t0, 1)
        peak = sampler.finish()
        res = {"process_rc": rc, "wall_s": wall, "gpu_peak": peak}
        for line in out.splitlines():
            if line.startswith("SMOKE_BLENDER_JSON "):
                try:
                    res.update(json.loads(line[len("SMOKE_BLENDER_JSON "):]))
                except Exception as e:  # noqa: BLE001
                    res["parse_error"] = repr(e)
        if not res.get("ok"):
            res["log_tail"] = out.strip().splitlines()[-40:]
        # the GPU must actually have been busy, otherwise the render ran somewhere else
        res["gpu_was_used"] = any(p["util_pct"] >= 50 and p["mem_mib"] >= 300 for p in peak.values())
        report["cycles"][backend] = res
        print(json.dumps(res, indent=1))

# ---------------------------------------------------------------- 4. ffmpeg
step("ffmpeg")
ff = shutil.which("ffmpeg")
report["ffmpeg_path"] = ff
if ff:
    rc, out = sh("ffmpeg -hide_banner -version | head -1; ffmpeg -hide_banner -encoders 2>/dev/null | "
                 "grep -E ' (libx264|libx265|libvpx-vp9|libsvtav1|libaom-av1|h264_nvenc|hevc_nvenc) ' | awk '{print $2}'")
    lines = out.strip().splitlines()
    report["ffmpeg_version"] = lines[0] if lines else ""
    report["ffmpeg_encoders"] = lines[1:]
    print(out)

# ---------------------------------------------------------------- 5. assets
step("poly haven reachability")
net = {}
for name, url in (("api", "https://api.polyhaven.com/types"),
                  ("cdn", "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/marble_01/marble_01_diff_1k.jpg")):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "olympiad-krillion-render/0.1"})
        with urllib.request.urlopen(req, timeout=30) as r:
            net[name] = {"status": r.status, "bytes": len(r.read())}
    except Exception as e:  # noqa: BLE001
        net[name] = {"error": repr(e)}
report["polyhaven"] = net
print(json.dumps(net))

# ---------------------------------------------------------------- verdict
cy = report["cycles"]
report["verdict"] = {
    "gpu_present": bool(report.get("gpus")),
    "blender_ok": bool(report.get("blender_runs")),
    "optix_ok": bool(cy.get("OPTIX", {}).get("ok") and cy.get("OPTIX", {}).get("gpu_was_used")),
    "cuda_ok": bool(cy.get("CUDA", {}).get("ok") and cy.get("CUDA", {}).get("gpu_was_used")),
    "ffmpeg_ok": bool(ff),
    "assets_reachable": all("status" in v and v["status"] == 200 for v in net.values()),
}
with open(os.path.join(WORK, "smoke_report.json"), "w") as f:
    json.dump(report, f, indent=1)
step("report")
print("SMOKE_REPORT_JSON " + json.dumps(report))
v = report["verdict"]
sys.exit(0 if (v["gpu_present"] and v["blender_ok"] and (v["optix_ok"] or v["cuda_ok"])) else 1)
