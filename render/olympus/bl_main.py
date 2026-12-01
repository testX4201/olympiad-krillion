"""Blender entry point. Usage: blender -b --factory-startup --python bl_main.py -- job.json"""
import json
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import bl_scene  # noqa: E402
from bl_util import log  # noqa: E402


def image_stats(path):
    img = bpy.data.images.load(path, check_existing=False)
    px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    rgb = px.reshape(-1, 4)[:, :3]
    return float(rgb.mean()), float(rgb.std())


def _targets(name):
    """Objects/collections named `name`; a trailing * matches every object whose name starts with the prefix."""
    if name.endswith("*"):
        found = [o for o in bpy.data.objects if o.name.startswith(name[:-1])]
    else:
        t = bpy.data.objects.get(name) or bpy.data.collections.get(name)
        found = [t] if t is not None else []
    if not found:
        raise RuntimeError("nothing in the scene is called %r" % name)
    return found


def render_one(path, st, u, variant, result):
    scene = bpy.context.scene
    if os.path.exists(path):
        os.remove(path)
    scene.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    if not os.path.exists(path):
        raise RuntimeError("render produced no file for u=%s" % u)
    mean, std = image_stats(path)
    rec = {"u": float(u), "variant": variant, "file": os.path.basename(path), "seconds": round(dt, 1),
           "mean": round(mean, 4), "std": round(std, 4), "cam": [round(float(c), 1) for c in st["pos"]],
           "exposure": round(float(st.get("exposure", 0.0)), 2)}
    result["frames"].append(rec)
    log("FRAME %s" % json.dumps(rec))


def run_stills(job, out_dir, result):
    variants = job.get("variants") or [{"name": "", "hide": []}]
    hideable = sorted({n for v in variants for n in v["hide"]})
    for v in variants:
        for name in hideable:                      # a name is an object or a collection
            for target in _targets(name):
                if target.hide_render != (name in v["hide"]):
                    target.hide_render = name in v["hide"]
        for u in v.get("stations", job["stations"]):
            st = bl_scene.apply_state(float(u))
            for name in v["hide"]:                 # apply_state may re-show things; the variant wins
                for target in _targets(name):
                    if not target.hide_render:
                        target.hide_render = True
            tag = ("_" + v["name"]) if v["name"] else ""
            render_one(os.path.join(out_dir, "u%04d%s.png" % (round(float(u) * 1000), tag)), st, u, v["name"], result)
    return sum(len(v.get("stations", job["stations"])) for v in variants)


def run_perf(job, out_dir, result):
    """Times the same views under different settings. Each config may set: cycles {attr: value},
    hide [names], ao_samples, devices {"kind": "CUDA"|"OPTIX", "limit": n}, stations [u...],
    state "full"|"lean"|"camera" (how much of the scene state is rewritten between frames)."""
    scene = bpy.context.scene
    c = scene.cycles
    keys = ("samples", "max_bounces", "diffuse_bounces", "glossy_bounces", "transmission_bounces", "volume_bounces",
            "volume_step_rate", "volume_max_steps", "adaptive_threshold", "adaptive_min_samples",
            "transparent_max_bounces", "use_adaptive_sampling")
    base = {k: getattr(c, k) for k in keys}
    ao_nodes = [n for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == "AMBIENT_OCCLUSION"]
    ao_base = [n.samples for n in ao_nodes]
    hidden = {}
    expected = 0
    for cfg in job["configs"]:
        name = cfg["name"]
        stations = cfg.get("stations", job["stations"])
        expected += len(stations)
        try:
            for o, was in hidden.items():
                o.hide_render = was
            hidden.clear()
            for k, v in base.items():
                setattr(c, k, v)
            for n, v in zip(ao_nodes, ao_base):
                n.samples = v
            for k, v in cfg.get("cycles", {}).items():
                setattr(c, k, v)
            if "ao_samples" in cfg:
                for n in ao_nodes:
                    n.samples = int(cfg["ao_samples"])
            if "devices" in cfg:
                log("devices -> %s" % bl_scene.set_devices(cfg["devices"]["kind"], cfg["devices"].get("limit")))
            hide = [t for nm in cfg.get("hide", []) for t in _targets(nm)]
            for k, u in enumerate(stations):
                mode = cfg.get("state", "full")
                st = bl_scene.apply_state(float(u), mode=mode if k else "full")
                for t in hide:
                    if t not in hidden:
                        hidden[t] = t.hide_render
                    if not t.hide_render:
                        t.hide_render = True
                log("PERF cfg=%s u=%s" % (name, u))
                render_one(os.path.join(out_dir, "p%05d_%s.png" % (round(float(u) * 10000), name)), st, u, name, result)
        except Exception:
            err = traceback.format_exc()
            result.setdefault("config_errors", {})[name] = err
            log("ERROR in config %s: %s" % (name, err.replace("\n", " | ")))
    failed = result.get("config_errors", {})
    result["expected"] = expected
    if "base" in failed:
        raise RuntimeError("the baseline config failed: %s" % failed["base"])
    return sum(len(cfg.get("stations", job["stations"])) for cfg in job["configs"] if cfg["name"] not in failed)


def run_anim(job, out_dir, result):
    """Frames start..end (step) of the climb, of `frames` in all. Stops early, cleanly, if the time budget
    runs out, and says where, so another job can pick up from there."""
    scene = bpy.context.scene
    n = int(job["frames"])
    a, b, step = int(job["start"]), int(job["end"]), int(job.get("step", 1))
    budget = float(job.get("budget_s", 1e12))
    bl_scene.animate_camera(n, float(job.get("shutter", 0.5)))
    t0 = time.time()
    times = []
    nxt = a
    for k in range(a, b, step):
        if times and (time.time() - t0) + 3.0 * max(times[-8:]) > budget:
            log("ANIM time budget reached before frame %d" % k)
            break
        u = k / (n - 1)
        scene.frame_set(k)
        st = bl_scene.apply_state(u, mode="sky")
        path = os.path.join(out_dir, "f%05d.png" % k)
        if os.path.exists(path):
            os.remove(path)
        scene.render.filepath = path
        t = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t
        if not os.path.exists(path):
            raise RuntimeError("render produced no file for frame %d" % k)
        mean, std = image_stats(path)
        if std < 0.004:
            raise RuntimeError("frame %d came out blank (mean %.3f, std %.4f)" % (k, mean, std))
        times.append(dt)
        result["frames"].append({"k": k, "u": round(u, 6), "seconds": round(dt, 2), "mean": round(mean, 4), "std": round(std, 4),
                                 "exposure": round(float(st.get("exposure", 0.0)), 2)})
        nxt = k + step
        if len(times) <= 3 or len(times) % 20 == 0:
            log("ANIM frame %d (%d of %d) %.1fs, mean so far %.1fs" % (k, len(times), len(range(a, b, step)), dt, sum(times) / len(times)))
    result["anim"] = {"frames": n, "start": a, "end": b, "step": step, "next": min(nxt, b) if nxt < b else b,
                      "complete": nxt >= b, "mean_s": round(sum(times) / max(1, len(times)), 2)}
    log("ANIM done: %d frames, next %s, complete %s" % (len(times), result["anim"]["next"], result["anim"]["complete"]))
    return 1


def run_export_blend(job, out_dir, result):
    """Build a self-contained packed .blend with all frames keyframed for external render farms (e.g. BlenderGrid)."""
    n = int(job.get("frames", 1541))
    shutter = float(job.get("shutter", 0.0))
    bl_scene.animate_all_for_blend(n, shutter=shutter)
    bpy.ops.file.pack_all()
    packed = sum(1 for im in bpy.data.images if im.packed_file is not None)
    unpacked = [im.name for im in bpy.data.images if im.packed_file is None and im.source == "FILE"]
    blend_name = job.get("blend_name", "olympus_1080p_centered.blend")
    blend_path = os.path.join(out_dir, blend_name)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    size_mb = round(os.path.getsize(blend_path) / (1024 * 1024), 2)
    result["blend"] = {"path": blend_path, "name": blend_name, "size_mb": size_mb,
                       "packed_images": packed, "unpacked_images": unpacked, "frames": n, "shutter": shutter}
    log("EXPORT BLEND %s (%.2f MB, %d packed images, %d unpacked)" % (blend_name, size_mb, packed, len(unpacked)))
    return 0


def main():
    job = json.load(open(sys.argv[sys.argv.index("--") + 1]))
    out_dir = job["out_dir"]
    os.makedirs(out_dir, exist_ok=True)
    result = {"ok": False, "frames": []}
    try:
        t0 = time.time()
        bl_scene.build_all(job)
        result["build_s"] = round(time.time() - t0, 1)
        if "bl_assets" in sys.modules:
            result["assets_info"] = sys.modules["bl_assets"].INFO
        log("scene built in %.1fs" % (time.time() - t0))
        mode = job.get("mode", "stills")
        need = {"perf": run_perf, "anim": run_anim, "stills": run_stills, "export_blend": run_export_blend}[mode](job, out_dir, result)
        result["ok"] = True if mode == "export_blend" else (len(result["frames"]) >= need)
    except Exception:
        result["error"] = traceback.format_exc()
        log("ERROR " + result["error"].replace("\n", " | "))
    with open(os.path.join(out_dir, "blender_result.json"), "w") as f:
        json.dump(result, f, indent=1)
    log("RESULT ok=%s frames=%d" % (result["ok"], len(result["frames"])))
    sys.stdout.flush()
    os._exit(0 if result["ok"] else 3)


main()
