#!/usr/bin/env python3
"""Run Olympus render jobs on Kaggle: bundle sources, push, wait, pull results.

  kj.py run   NAME [--stations 0,0.5,1] [--res 960x540] [--spp 64] [--groups sky,tex] [--wait 540]   stills / tests
  kj.py anim  NAME --slug S --frames N --start A --end B [--step K] [--res 1280x720] [--spp 64]      a stretch of the climb
  kj.py asm   NAME --sources slug1,slug2 --extra job.json                                            assemble + encode (CPU)
  kj.py wait  NAME [--slug S] [--wait 540]
  kj.py pull  NAME [--slug S]

Results land in render/out/NAME/ (frame tars stay on Kaggle; the assembly job reads them there).
Uses the Kaggle CLI in render/.venv and the user's own token.
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
KAGGLE = os.path.join(HERE, ".venv", "bin", "kaggle")
OWNER = "testx01"
DEFAULT_SLUG = "olympus-lookdev"
SOURCES = ["world.py", "bl_util.py", "bl_terrain.py", "bl_scene.py", "bl_assets.py", "bl_props.py", "bl_main.py",
           "manifest.json"]
ALL_GROUPS = "sky,tex,rocks,props,plants"
NOT_TAR = r"^(?!.*\.tar$).*$"        # frame tars stay on Kaggle; everything else is small


def kaggle(*args, check=True):
    p = subprocess.run([KAGGLE, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if check and p.returncode != 0:
        raise SystemExit("kaggle %s failed:\n%s" % (" ".join(args), p.stdout))
    return p.stdout


def build(name, job, slug, script="driver.py", gpu=True, kernel_sources=(), src_dir=None):
    """src_dir: take the scene code from there instead of render/olympus. Every job of one climb must be
    built from the same code, or the pieces will not match; climb.py points this at a frozen copy."""
    d = os.path.join(HERE, "_build", name)
    os.makedirs(d, exist_ok=True)
    src_dir = src_dir or os.path.join(HERE, "olympus")
    with open(os.path.join(src_dir, script)) as f:
        body = f.read()
    with open(os.path.join(d, "kernel.py"), "w") as f:
        if script == "driver.py":
            blob = {}
            for s in SOURCES:
                with open(os.path.join(src_dir, s)) as g:
                    blob[s] = g.read()
            b64 = base64.b64encode(zlib.compress(json.dumps(blob).encode("utf-8"), 9)).decode("ascii")
            f.write("BUNDLE_B64 = %r\n" % b64)
        f.write("JOB_JSON = %r\n" % json.dumps(job))
        f.write(body)
    meta = {"id": "%s/%s" % (OWNER, slug), "title": slug, "code_file": "kernel.py", "language": "python",
            "kernel_type": "script", "is_private": "true", "enable_gpu": "true" if gpu else "false", "enable_tpu": "false",
            "enable_internet": "true", "dataset_sources": [], "competition_sources": [],
            "kernel_sources": ["%s/%s" % (OWNER, k) for k in kernel_sources], "model_sources": []}
    with open(os.path.join(d, "kernel-metadata.json"), "w") as f:
        json.dump(meta, f, indent=1)
    subprocess.run([sys.executable, "-m", "py_compile", os.path.join(d, "kernel.py")], check=True)
    return d


def push(d, timeout, gpu=True):
    args = ["kernels", "push", "-p", d, "-t", str(timeout)]
    if gpu:
        args += ["--accelerator", "NvidiaTeslaT4"]
    out = kaggle(*args).strip()
    if "successfully pushed" not in out:          # the CLI exits 0 even when Kaggle refuses the push
        raise SystemExit("push refused: %s" % out[-400:])
    return out.splitlines()[-1]


def status(slug):
    out = kaggle("kernels", "status", "%s/%s" % (OWNER, slug), check=False).strip().splitlines()
    line = out[-1] if out else ""
    return line.split("KernelWorkerStatus.")[-1].strip('" ') if "KernelWorkerStatus." in line else line


def wait(slug, seconds):
    t = time.time()
    last = None
    while True:
        s = status(slug)
        if s != last:
            print("[%4.0fs] status %s" % (time.time() - t, s), flush=True)
            last = s
        if s not in ("RUNNING", "QUEUED", "PENDING", "NEW"):
            return s
        if time.time() - t > seconds:
            print("still %s after %ds; run `kj.py wait` again" % (s, seconds))
            return None
        time.sleep(12)


def fetch(name, slug, pattern=None):
    out = os.path.join(HERE, "out", name)
    os.makedirs(out, exist_ok=True)
    args = ["kernels", "output", "%s/%s" % (OWNER, slug), "-p", out, "-o", "-q"]
    if pattern:
        args += ["--file-pattern", pattern]
    kaggle(*args)
    return out


def tail_log(out, slug, n):
    p = os.path.join(out, slug + ".log")
    if not os.path.exists(p):
        return
    try:
        rows = json.load(open(p))
    except Exception as e:  # noqa: BLE001
        print("could not parse log: %r" % e)
        return
    text = "".join(r.get("data", "") for r in rows).splitlines()
    print("\n".join(text[-n:]))


def pull(name, slug):
    out = fetch(name, slug, NOT_TAR)
    rp = os.path.join(out, "report.json")
    if not os.path.exists(rp):
        print("NO report.json; kernel log tail:")
        tail_log(out, slug, 40)
        return False
    r = json.load(open(rp))
    st = r.get("steps", {})
    print("ok=%s total=%ss gpus=%s" % (r.get("ok"), r.get("total_s"), r.get("gpus")))
    if "video" in r or r.get("job", {}).get("frame_list"):
        print("gather:", st.get("gather"))
        for e in st.get("encode", []):
            print("  %-22s %s %dx%d %d frames %.1fs %.1f MB %.0f kb/s (%ss to encode)" % (
                e["file"], e["codec"], e["width"], e["height"], e["frames"], e["duration"], e["bytes"] / 1e6, e["bit_rate"] / 1e3, e["seconds"]))
        print("stills:", st.get("stills"), {k: v for k, v in st.items() if k.startswith("av1_")})
    else:
        print("assets:", st.get("assets"))
        rn = st.get("render", {})
        res = rn.get("result", {})
        print("render: rc=%s %ss gpu_peak=%s build=%ss" % (rn.get("rc"), rn.get("seconds"), rn.get("gpu_peak"), res.get("build_s")))
        if r.get("job", {}).get("mode") == "anim":
            print("anim:", res.get("anim"))
            print("collect:", st.get("collect"))
            if r.get("render_error"):
                print("RENDER ERROR:", r["render_error"])
        else:
            for fr in res.get("frames", []):
                print("  u=%.4f %-8s %5.1fs mean=%.3f std=%.3f ev=%s cam=%s" % (fr["u"], fr.get("variant", ""), fr["seconds"], fr["mean"], fr["std"], fr.get("exposure"), fr["cam"]))
    if not r.get("ok"):
        print("ERROR:\n" + str(r.get("error")))
        tail_log(out, slug, 30)
    return bool(r.get("ok"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "anim", "asm", "wait", "pull"])
    ap.add_argument("name")
    ap.add_argument("--stations", default="0,0.1,0.2,0.3,0.5,0.7,0.9,1.0")
    ap.add_argument("--res", default="960x540")
    ap.add_argument("--spp", type=int, default=64)
    ap.add_argument("--groups", default=ALL_GROUPS)
    ap.add_argument("--wait", type=int, default=540)
    ap.add_argument("--timeout", type=int, default=3300, help="Kaggle run time limit, seconds")
    ap.add_argument("--core-step", type=float, default=0.25, help="spacing of the dense terrain mesh, metres")
    ap.add_argument("--slug", default=DEFAULT_SLUG, help="Kaggle notebook to run in (a second one runs at the same time)")
    ap.add_argument("--extra", default="", help="JSON file whose keys are merged into the job")
    ap.add_argument("--variants", default="", help="name:obj+obj,name2:obj  (objects/collections to hide per variant)")
    ap.add_argument("--frames", type=int, help="anim: frames in the whole climb")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--shutter", type=float, default=0.5)
    ap.add_argument("--sources", default="", help="asm: slugs of the render jobs whose frames to use")
    a = ap.parse_args()
    extra = json.load(open(a.extra)) if a.extra else {}
    if a.cmd in ("run", "anim"):
        w, h = (int(v) for v in a.res.split("x"))
        job = {"name": a.name, "mode": "stills", "width": w, "height": h, "samples": a.spp, "asset_groups": a.groups.split(","),
               "blender_timeout_s": a.timeout - 480, "core_step": a.core_step}
        if a.cmd == "run":
            job["stations"] = [float(v) for v in a.stations.split(",")]
            if a.variants:
                job["variants"] = [{"name": v.split(":")[0], "hide": [x for x in v.split(":")[1].split("+") if x]} for v in a.variants.split(",")]
        else:
            if not a.frames or a.end is None:
                raise SystemExit("anim needs --frames and --end")
            job.update({"mode": "anim", "frames": a.frames, "start": a.start, "end": a.end, "step": a.step, "shutter": a.shutter,
                        "budget_s": a.timeout - 480 - 420})
        job.update(extra)
        d = build(a.name, job, a.slug)
        print(push(d, a.timeout))
        time.sleep(8)
    elif a.cmd == "asm":
        job = {"name": a.name}
        job.update(extra)
        slug = a.slug if a.slug != DEFAULT_SLUG else "olympus-assemble"
        a.slug = slug
        d = build(a.name, job, slug, script="assemble.py", gpu=False, kernel_sources=[s for s in a.sources.split(",") if s])
        print(push(d, a.timeout, gpu=False))
        time.sleep(8)
    if a.cmd != "pull":
        s = wait(a.slug, a.wait)
        if s is None:
            return 2
        if s != "COMPLETE":
            print("kernel ended with status %s" % s)
    return 0 if pull(a.name, a.slug) else 1


if __name__ == "__main__":
    sys.exit(main())
