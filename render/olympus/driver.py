# Kaggle-side driver. The build step prepends BUNDLE_B64 (the olympus/ sources) and JOB_JSON.
# It installs Blender, fetches and verifies the pinned assets, runs the Blender job, and writes
# everything worth keeping to /kaggle/working. It always leaves report.json behind; "ok" in that
# file is the verdict.
import base64
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import zlib

BLENDER_VERSION = "4.5.16"
BLENDER_URL = "https://download.blender.org/release/Blender4.5/blender-4.5.16-linux-x64.tar.xz"
BLENDER_SHA256 = "23432b064977908beb1ab4b7f32f024e7331105c875c187dce002aff84b10c11"
UA = "olympiad-krillion-render/0.1"

JOB = json.loads(JOB_JSON)  # noqa: F821  (injected)
WORK = "/kaggle/working" if os.path.isdir("/kaggle/working") else os.path.abspath("kaggle_working")
ROOT = "/tmp/olympus"
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
FRAMES = os.path.join(ROOT, "frames")
REPORT = {"ok": False, "job": JOB, "steps": {}}
T0 = time.time()


def say(msg):
    print("[%6.1fs] %s" % (time.time() - T0, msg), flush=True)


def sh(cmd, timeout=900):
    p = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                       text=True, errors="replace")
    return p.returncode, p.stdout


def digest(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest, size=None, md5=None, sha256=None, attempts=4):
    """Download to dest, verifying size and checksum. Returns True when the file on disk is verified."""
    def good():
        if not os.path.exists(dest):
            return False
        if size is not None and os.path.getsize(dest) != size:
            return False
        if md5 is not None and digest(dest, "md5") != md5:
            return False
        if sha256 is not None and digest(dest, "sha256") != sha256:
            return False
        return True

    if good():
        return True
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"
    for k in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(part, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            os.replace(part, dest)
            if good():
                return True
            os.remove(dest)
        except Exception as e:  # noqa: BLE001
            last = repr(e)
            say("retry %d for %s: %s" % (k + 1, os.path.basename(dest), last))
        time.sleep(2 + 3 * k)
    return False


class GpuSampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self._halt = threading.Event()
        self.peak = {}

    def run(self):
        q = "nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader,nounits"
        while not self._halt.is_set():
            try:
                rc, out = sh(q, 20)
            except Exception:  # noqa: BLE001
                rc, out = 1, ""
            if rc == 0:
                for line in out.strip().splitlines():
                    parts = [x.strip() for x in line.split(",")]
                    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
                        p = self.peak.setdefault(parts[0], {"util_pct": 0, "mem_mib": 0})
                        p["util_pct"] = max(p["util_pct"], int(parts[1]))
                        p["mem_mib"] = max(p["mem_mib"], int(parts[2]))
            self._halt.wait(2.0)

    def finish(self):
        self._halt.set()
        self.join(timeout=30)
        return self.peak


def step_sources():
    blob = json.loads(zlib.decompress(base64.b64decode(BUNDLE_B64)).decode("utf-8"))  # noqa: F821  (injected)
    os.makedirs(SRC, exist_ok=True)
    for name, text in blob.items():
        if "/" in name or ".." in name:
            raise RuntimeError("unexpected bundle member %r" % name)
        with open(os.path.join(SRC, name), "w") as f:
            f.write(text)
    REPORT["steps"]["sources"] = sorted(blob)
    return json.loads(blob["manifest.json"])


def step_blender():
    tarball = os.path.join(ROOT, os.path.basename(BLENDER_URL))
    if not download(BLENDER_URL, tarball, sha256=BLENDER_SHA256):
        raise RuntimeError("Blender download failed verification")
    rc, out = sh("tar -xJf %s -C %s" % (tarball, ROOT), 900)
    exe = os.path.join(ROOT, "blender-%s-linux-x64" % BLENDER_VERSION, "blender")
    if rc != 0 or not os.path.exists(exe):
        raise RuntimeError("Blender extract failed: %s" % out[-500:])
    rc, out = sh("%s -b --version" % exe, 120)
    if rc != 0:
        raise RuntimeError("Blender does not run: %s" % out[-800:])
    REPORT["steps"]["blender"] = out.strip().splitlines()[0]
    return exe


def step_assets(manifest):
    groups = set(JOB["asset_groups"])
    todo = [f for f in manifest["files"] if f["group"] in groups]
    t = time.time()

    def one(f):
        return f["dest"], download(f["url"], os.path.join(ASSETS, f["dest"]), size=f["size"], md5=f["md5"])

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(one, todo))
    failed = [d for d, ok in results if not ok]
    REPORT["steps"]["assets"] = {"files": len(todo), "mb": round(sum(f["size"] for f in todo) / 1e6, 1),
                                 "seconds": round(time.time() - t, 1), "failed": failed}
    if failed:
        raise RuntimeError("asset verification failed for: %s" % ", ".join(failed[:8]))


def step_render(exe):
    os.makedirs(FRAMES, exist_ok=True)
    job = dict(JOB)
    job["out_dir"] = FRAMES
    job_path = os.path.join(ROOT, "job.json")
    with open(job_path, "w") as f:
        json.dump(job, f)
    env = dict(os.environ, OLYMPUS_ASSETS=ASSETS)
    cmd = [exe, "-b", "--factory-startup", "--python", os.path.join(SRC, "bl_main.py"), "--", job_path]
    log_path = os.path.join(WORK, "blender.log")
    sampler = GpuSampler()
    sampler.start()
    t = time.time()
    deadline = t + float(JOB.get("blender_timeout_s", 3000))
    with open(log_path, "w") as logf:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env)
        killer = threading.Timer(max(1.0, deadline - time.time()), p.kill)
        killer.start()
        try:
            for line in p.stdout:
                logf.write(line)
                if line.startswith("OLY ") or "Traceback" in line or line.startswith("Error"):
                    say(line.rstrip()[:600])
        finally:
            rc = p.wait()
            killer.cancel()
    peak = sampler.finish()
    res_path = os.path.join(FRAMES, "blender_result.json")
    result = json.load(open(res_path)) if os.path.exists(res_path) else {"ok": False, "error": "no result file"}
    REPORT["steps"]["render"] = {"rc": rc, "seconds": round(time.time() - t, 1), "gpu_peak": peak, "result": result,
                                 "gpu_was_used": any(v["util_pct"] >= 50 and v["mem_mib"] >= 300 for v in peak.values())}
    if JOB.get("mode") == "anim":
        # every finished frame is on disk and worth keeping, whatever happened to the process afterwards
        if rc != 0 or not result.get("ok"):
            REPORT["render_error"] = "Blender ended early (rc=%s): %s" % (rc, str(result.get("error", ""))[-1500:])
            say(REPORT["render_error"])
        return result
    if rc != 0 or not result.get("ok"):
        raise RuntimeError("Blender job failed (rc=%s): %s" % (rc, str(result.get("error", ""))[-1500:]))
    if JOB.get("mode") != "export_blend" and not REPORT["steps"]["render"]["gpu_was_used"]:
        raise RuntimeError("render finished but the GPU was never busy")
    return result


def step_collect_anim(result):
    """Pack the rendered frames, untouched, into one tar for the assembly job, and make a contact sheet."""
    import tarfile
    from PIL import Image, ImageDraw
    want = range(int(JOB["start"]), int(JOB["end"]), int(JOB.get("step", 1)))
    good, bad = [], []
    for k in want:
        path = os.path.join(FRAMES, "f%05d.png" % k)
        if not os.path.exists(path):
            continue
        try:
            with Image.open(path) as im:
                im.load()
                ok = im.size == (JOB["width"], JOB["height"])
        except Exception:  # noqa: BLE001
            ok = False
        (good if ok else bad).append(k)
    # only an unbroken run from the start is usable: the next job resumes at the first gap
    have = set(good)
    run = []
    for k in want:
        if k not in have:
            break
        run.append(k)
    if not run:
        raise RuntimeError("no usable frames (found %d, unreadable %d)" % (len(good), len(bad)))
    name = "frames_%05d_%05d.tar" % (run[0], run[-1])
    with tarfile.open(os.path.join(WORK, name), "w") as tar:
        for k in run:
            tar.add(os.path.join(FRAMES, "f%05d.png" % k), arcname="f%05d.png" % k)
    step = int(JOB.get("step", 1))
    nxt = run[-1] + step
    by_k = {fr["k"]: fr for fr in result.get("frames", [])}
    secs = [by_k[k]["seconds"] for k in run if k in by_k]
    picks = [run[int(round(i * (len(run) - 1) / 11.0))] for i in range(12)] if len(run) >= 12 else run
    thumbs = []
    for k in picks:
        im = Image.open(os.path.join(FRAMES, "f%05d.png" % k)).convert("RGB")
        im.thumbnail((640, 360))
        thumbs.append((im, "frame %d  %.1f MOHS  %ss" % (k, 50.0 * k / (JOB["frames"] - 1), by_k.get(k, {}).get("seconds", "?"))))
    w, h = thumbs[0][0].size
    cols = 4 if len(thumbs) > 6 else 3
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + 18)), (14, 14, 16))
    d = ImageDraw.Draw(sheet)
    for i, (th, label) in enumerate(thumbs):
        x, y = (i % cols) * w, (i // cols) * (h + 18)
        sheet.paste(th, (x, y))
        d.text((x + 4, y + h + 3), label, fill=(235, 235, 235))
    sheet.save(os.path.join(WORK, "sheet.jpg"), quality=88)
    # three consecutive frames at full size, to judge motion blur and frame-to-frame noise
    mid = len(run) // 2
    for j, k in enumerate(run[mid:mid + 3]):
        Image.open(os.path.join(FRAMES, "f%05d.png" % k)).convert("RGB").save(os.path.join(WORK, "seq_%d_f%05d.jpg" % (j, k)), quality=92)
    REPORT["steps"]["collect"] = {
        "tar": name, "bytes": os.path.getsize(os.path.join(WORK, name)), "frames": len(run), "first": run[0], "last": run[-1],
        "next": nxt if nxt < int(JOB["end"]) else int(JOB["end"]), "complete": nxt >= int(JOB["end"]), "unreadable": bad,
        "mean_s": round(sum(secs) / max(1, len(secs)), 2), "max_s": max(secs) if secs else None,
        "slowest": sorted(((by_k[k]["seconds"], k) for k in run if k in by_k), reverse=True)[:5],
    }
    say("collected %s" % json.dumps(REPORT["steps"]["collect"]))


PROBE_PY = r"""
import json, sys, time, os
import bpy
out = {"argv": sys.argv[-2:]}
try:
    import openvdb
    out["openvdb"] = getattr(openvdb, "__file__", "builtin")
except Exception as e:
    out["openvdb"] = "missing: %r" % (e,)
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=200)
    for i in range(60):
        bpy.ops.mesh.primitive_cube_add(size=2, location=((i % 10) * 4 - 20, (i // 10) * 4 - 10, 1))
    bpy.ops.object.light_add(type="SUN", rotation=(0.9, 0.0, 0.6))
    bpy.context.object.data.energy = 4.0
    bpy.ops.object.camera_add(location=(0, -45, 14), rotation=(1.25, 0, 0))
    scene.camera = bpy.context.object
    scene.world = bpy.data.worlds.new("w")
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    out["engines"] = engines
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.eevee.taa_render_samples = 64
    times = []
    for k in range(3):
        scene.render.filepath = "/tmp/olympus/probe_%s_%d.png" % (sys.argv[-1], k)
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times.append(round(time.time() - t, 2))
    out["seconds"] = times
    out["file_ok"] = os.path.exists(scene.render.filepath)
    try:
        import gpu
        out["renderer"] = gpu.platform.renderer_get()
        out["vendor"] = gpu.platform.vendor_get()
        out["backend"] = gpu.platform.backend_type_get()
    except Exception as e:
        out["gpu_info_error"] = repr(e)
except Exception as e:
    import traceback
    out["error"] = traceback.format_exc()
print("PROBE " + json.dumps(out), flush=True)
"""


def step_probe(exe):
    """Can the rasteriser (EEVEE) run on this machine's GPU without a display? Informational only."""
    path = os.path.join(ROOT, "probe.py")
    with open(path, "w") as f:
        f.write(PROBE_PY)
    res = {}
    rc, out = sh("ls /usr/share/glvnd/egl_vendor.d /usr/share/vulkan/icd.d /etc/vulkan/icd.d 2>&1; "
                 "ls /usr/lib/x86_64-linux-gnu | grep -i -E 'libEGL|libGLX|nvidia|vulkan' | head -40", 30)
    res["libs"] = out.strip().splitlines()[-45:]
    for backend in ("opengl", "vulkan"):
        try:
            rc, out = sh("%s -b --factory-startup --gpu-backend %s --python %s -- %s 2>&1" % (exe, backend, path, backend), 300)
            line = [ln for ln in out.splitlines() if ln.startswith("PROBE ")]
            res[backend] = {"rc": rc, "result": json.loads(line[-1][6:]) if line else None, "tail": out.strip().splitlines()[-12:]}
        except Exception as e:  # noqa: BLE001
            res[backend] = {"error": repr(e)}
        say("probe %s: %s" % (backend, json.dumps(res[backend])[:900]))
    rc, out = sh("nvidia-smi --query-gpu=index,memory.used --format=csv,noheader", 30)
    res["gpu_after"] = out.strip().splitlines()
    REPORT["steps"]["probe"] = res


def step_collect(result):
    from PIL import Image, ImageDraw
    out = os.path.join(WORK, "stills")
    os.makedirs(out, exist_ok=True)
    thumbs = []
    for fr in result["frames"]:
        src = os.path.join(FRAMES, fr["file"])
        im = Image.open(src).convert("RGB")
        im.save(os.path.join(out, fr["file"].replace(".png", ".jpg")), quality=93, subsampling=0)
        if JOB.get("keep_png"):
            shutil.copy(src, os.path.join(out, fr["file"]))
        th = im.copy()
        th.thumbnail((640, 360))
        thumbs.append((th, "u=%.3f  %.1f MOHS  %.0fs  %s" % (fr["u"], 50 * fr["u"], fr["seconds"], fr.get("variant", ""))))
    if thumbs:
        cols = 3 if len(thumbs) > 4 else 2
        w, h = thumbs[0][0].size
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * w, rows * (h + 18)), (14, 14, 16))
        d = ImageDraw.Draw(sheet)
        for k, (th, label) in enumerate(thumbs):
            x, y = (k % cols) * w, (k // cols) * (h + 18)
            sheet.paste(th, (x, y))
            d.text((x + 4, y + h + 3), label, fill=(235, 235, 235))
        sheet.save(os.path.join(WORK, "sheet.jpg"), quality=88)
    REPORT["steps"]["collect"] = {"stills": len(thumbs)}


def main():
    try:
        rc, out = sh("nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader")
        REPORT["gpus"] = out.strip().splitlines() if rc == 0 else []
        say("gpus: %s" % REPORT["gpus"])
        manifest = step_sources()
        exe = step_blender()
        say("blender ready: %s" % REPORT["steps"]["blender"])
        step_assets(manifest)
        say("assets ready: %s" % REPORT["steps"]["assets"])
        result = step_render(exe)
        if JOB.get("mode") == "anim":
            step_collect_anim(result)
            REPORT["ok"] = "render_error" not in REPORT
        elif JOB.get("mode") == "export_blend":
            binfo = result.get("blend") or {}
            src_blend = binfo.get("path")
            if src_blend and os.path.exists(src_blend):
                dst_blend = os.path.join(WORK, os.path.basename(src_blend))
                shutil.copy(src_blend, dst_blend)
                REPORT["steps"]["export_blend"] = binfo
                REPORT["ok"] = "render_error" not in REPORT
            else:
                REPORT["error"] = "export_blend produced no .blend file"
        else:
            step_collect(result)
            REPORT["ok"] = True
        if JOB.get("probe"):
            try:
                step_probe(exe)
            except Exception:  # noqa: BLE001
                REPORT["steps"]["probe"] = {"error": traceback.format_exc()}
    except Exception:  # noqa: BLE001
        REPORT["error"] = traceback.format_exc()
        say("FAILED\n" + REPORT["error"])
    REPORT["total_s"] = round(time.time() - T0, 1)
    with open(os.path.join(WORK, "report.json"), "w") as f:
        json.dump(REPORT, f, indent=1)
    say("report written, ok=%s" % REPORT["ok"])


main()
