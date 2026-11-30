# Kaggle-side assembly job (CPU only). The build step prepends JOB_JSON.
# Reads the frame tars written by the render jobs (attached as kernel outputs under /kaggle/input),
# checks that every expected frame is there exactly once and decodes, and encodes the climb video.
# Always leaves report.json behind; "ok" in that file is the verdict.
import glob
import json
import os
import shutil
import subprocess
import tarfile
import time
import traceback

JOB = json.loads(JOB_JSON)  # noqa: F821  (injected)
WORK = "/kaggle/working" if os.path.isdir("/kaggle/working") else os.path.abspath("kaggle_working")
TMP = "/tmp/asm"
OUT = os.path.join(WORK, "climb")
REPORT = {"ok": False, "job": JOB, "steps": {}}
T0 = time.time()


def say(msg):
    print("[%6.1fs] %s" % (time.time() - T0, msg), flush=True)


def sh(cmd, timeout=3600):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, text=True, errors="replace")
    return p.returncode, p.stdout


def step_gather():
    from PIL import Image
    tars = sorted(glob.glob("/kaggle/input/**/frames_*.tar", recursive=True))
    REPORT["steps"]["tars"] = [(t, os.path.getsize(t)) for t in tars]
    if not tars:
        listing = []
        for root, dirs, files in os.walk("/kaggle/input"):
            listing.append((root, files[:6]))
            if len(listing) > 30:
                break
        raise RuntimeError("no frame tars under /kaggle/input: %s" % listing)
    fdir = os.path.join(TMP, "frames")
    os.makedirs(fdir, exist_ok=True)
    seen = {}
    dup = []
    for t in tars:
        with tarfile.open(t) as tar:
            for m in tar.getmembers():
                base = os.path.basename(m.name)
                if not (m.isfile() and base.startswith("f") and base.endswith(".png") and base[1:-4].isdigit()):
                    raise RuntimeError("unexpected member %r in %s" % (m.name, t))
                k = int(base[1:-4])
                if k in seen:
                    dup.append(k)
                    continue
                with tar.extractfile(m) as src, open(os.path.join(fdir, base), "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
                seen[k] = t
    fl = JOB["frame_list"]
    want = list(range(fl["start"], fl["end"], fl["step"]))
    missing = [k for k in want if k not in seen]
    extra = sorted(set(seen) - set(want))
    if missing:
        raise RuntimeError("%d frames missing, first %s" % (len(missing), missing[:12]))
    size = (JOB["width"], JOB["height"])
    seq = os.path.join(TMP, "seq")
    os.makedirs(seq, exist_ok=True)
    for i, k in enumerate(want):
        path = os.path.join(fdir, "f%05d.png" % k)
        with Image.open(path) as im:
            im.load()
            if im.size != size:
                raise RuntimeError("frame %d is %s, expected %s" % (k, im.size, size))
        os.symlink(path, os.path.join(seq, "s%05d.png" % i))
    REPORT["steps"]["gather"] = {"frames": len(want), "duplicates": len(dup), "extra": len(extra), "seconds": round(time.time() - T0, 1)}
    say("gathered %s" % REPORT["steps"]["gather"])
    return want, seq, fdir


def probe(path):
    rc, out = sh(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                  "stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,nb_read_frames,color_space,color_range:format=duration,size,bit_rate",
                  "-of", "json", path], 1800)
    if rc != 0:
        raise RuntimeError("ffprobe failed on %s: %s" % (path, out[-400:]))
    j = json.loads(out)
    st = j["streams"][0]
    return {"codec": st.get("codec_name"), "profile": st.get("profile"), "width": st.get("width"), "height": st.get("height"),
            "pix_fmt": st.get("pix_fmt"), "rate": st.get("r_frame_rate"), "frames": int(st.get("nb_read_frames", -1)),
            "color_space": st.get("color_space"), "color_range": st.get("color_range"),
            "duration": float(j["format"]["duration"]), "bytes": int(j["format"]["size"]), "bit_rate": int(j["format"].get("bit_rate", 0))}


def step_encode(want, seq):
    fps = int(JOB["fps"])
    n = len(want)
    os.makedirs(OUT, exist_ok=True)
    rc, enc = sh(["ffmpeg", "-hide_banner", "-encoders"], 60)
    vf = []
    if JOB.get("deflicker"):
        vf.append("atadenoise=0a=0.02:0b=0.04:1a=0.02:1b=0.04:2a=0.02:2b=0.04:s=5")   # averages out render noise that changes from frame to frame
    vf.append("scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int")
    vf.append("format=yuv420p")
    common = ["ffmpeg", "-hide_banner", "-y", "-framerate", str(fps), "-i", os.path.join(seq, "s%05d.png"), "-vf", ",".join(vf),
              "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-an"]
    outs = []
    h = JOB["h264"]
    name = "%s-h264.mp4" % JOB["name"]
    # aq-mode 3 spends more bits on dark, smooth areas (fog, dusk sky), which is where 8-bit video bands
    cmd = common + ["-c:v", "libx264", "-preset", h.get("preset", "slow"), "-crf", str(h["crf"]), "-profile:v", "high",
                    "-g", str(fps), "-keyint_min", str(fps), "-sc_threshold", "0", "-bf", "2",
                    "-x264-params", "aq-mode=3:aq-strength=1.0", "-movflags", "+faststart", os.path.join(OUT, name)]
    t = time.time()
    rc, out = sh(cmd, 7200)
    if rc != 0:
        raise RuntimeError("x264 encode failed: %s" % out[-1500:])
    info = probe(os.path.join(OUT, name))
    info.update({"file": name, "seconds": round(time.time() - t, 1), "type": 'video/mp4; codecs="avc1.640020"'})
    outs.append(info)
    a = JOB.get("av1")
    if a:
        lib = "libsvtav1" if " libsvtav1 " in enc else ("libaom-av1" if " libaom-av1 " in enc else None)
        if lib is None:
            REPORT["steps"]["av1_skipped"] = "no AV1 encoder in this ffmpeg"
        else:
            name = "%s-av1.mp4" % JOB["name"]
            extra = (["-preset", str(a.get("preset", 6)), "-svtav1-params", "film-grain=%d" % a.get("grain", 4)]
                     if lib == "libsvtav1" else ["-cpu-used", "4", "-row-mt", "1", "-b:v", "0"])
            cmd = common + ["-c:v", lib, "-crf", str(a["crf"]), "-g", str(fps)] + extra + ["-movflags", "+faststart", os.path.join(OUT, name)]
            t = time.time()
            rc, out = sh(cmd, 14400)
            if rc != 0:
                REPORT["steps"]["av1_error"] = out[-1200:]
            else:
                info = probe(os.path.join(OUT, name))
                info.update({"file": name, "seconds": round(time.time() - t, 1), "type": 'video/mp4; codecs="av01.0.05M.08"', "encoder": lib})
                outs.append(info)
    for info in outs:
        if info["frames"] != n or info["width"] != JOB["width"] or info["height"] != JOB["height"]:
            raise RuntimeError("%s is wrong: %s (expected %d frames %dx%d)" % (info["file"], info, n, JOB["width"], JOB["height"]))
    REPORT["steps"]["encode"] = outs
    say("encoded %s" % json.dumps(outs))
    # a few frames decoded back out of each encoded file, next to the same frames as rendered, to judge what encoding cost
    probes = JOB.get("probe_frames") or []
    if probes:
        pdir = os.path.join(WORK, "probe")
        os.makedirs(pdir, exist_ok=True)
        from PIL import Image
        for i in probes:
            i = max(0, min(n - 1, int(i)))
            Image.open(os.path.join(seq, "s%05d.png" % i)).convert("RGB").save(os.path.join(pdir, "f%05d_render.jpg" % i), quality=95)
            for info in outs:
                tag = info["codec"]
                rc, out = sh(["ffmpeg", "-hide_banner", "-y", "-i", os.path.join(OUT, info["file"]), "-vf", "select=eq(n\\,%d)" % i,
                              "-frames:v", "1", "-q:v", "1", os.path.join(pdir, "f%05d_%s.jpg" % (i, tag))], 600)
                if rc != 0:
                    REPORT["steps"].setdefault("probe_errors", []).append(out[-300:])
    return outs


def step_stills(want, fdir):
    from PIL import Image
    spec = JOB.get("stills")
    if not spec:
        return []
    sdir = os.path.join(OUT, "stills")
    os.makedirs(sdir, exist_ok=True)
    total = JOB["frames_total"]
    out = []
    for k in want:
        if k % spec["every"]:
            continue
        im = Image.open(os.path.join(fdir, "f%05d.png" % k)).convert("RGB")
        if spec.get("width") and spec["width"] != im.size[0]:
            im = im.resize((spec["width"], round(im.size[1] * spec["width"] / im.size[0])), Image.LANCZOS)
        name = "u%04d.jpg" % round(7000 * k / (total - 1))
        im.save(os.path.join(sdir, name), quality=spec.get("quality", 82), optimize=True, progressive=True)
        out.append({"units": round(7000 * k / (total - 1)), "file": "stills/" + name})
    REPORT["steps"]["stills"] = {"count": len(out), "bytes": sum(os.path.getsize(os.path.join(OUT, s["file"])) for s in out)}
    return out


def main():
    try:
        rc, out = sh(["ffmpeg", "-version"], 60)
        REPORT["ffmpeg"] = out.splitlines()[0] if rc == 0 else None
        if rc != 0:
            raise RuntimeError("no ffmpeg on this machine")
        want, seq, fdir = step_gather()
        outs = step_encode(want, seq)
        stills = step_stills(want, fdir)
        video = {"name": JOB["name"], "frames": len(want), "fps": int(JOB["fps"]), "width": JOB["width"], "height": JOB["height"],
                 "sources": [{"file": o["file"], "type": o["type"], "bytes": o["bytes"]} for o in sorted(outs, key=lambda o: o["bytes"])],
                 "stills": stills}
        with open(os.path.join(OUT, "video.json"), "w") as f:
            json.dump(video, f, indent=1)
        REPORT["video"] = video
        REPORT["ok"] = True
    except Exception:  # noqa: BLE001
        REPORT["error"] = traceback.format_exc()
        say("FAILED\n" + REPORT["error"])
    REPORT["total_s"] = round(time.time() - T0, 1)
    with open(os.path.join(WORK, "report.json"), "w") as f:
        json.dump(REPORT, f, indent=1)
    say("report written, ok=%s" % REPORT["ok"])


main()
