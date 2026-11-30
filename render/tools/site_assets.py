"""Install a finished climb into the site: copies the encoded video(s), prepares the rest stills, and writes
public/climb/climb.json, which is the only thing the site reads to find them.

  python3 tools/site_assets.py --video out/ASM/climb [--stills out/STILLS_A/stills out/STILLS_B/stills] [--grid 50]

--video   folder written by the assembly job (video.json + the mp4 files [+ stills made from video frames])
--stills  folders of full-quality stills named uNNNN.jpg where NNNN = round(1000 * u); they replace any
          stills that came with the video, are re-encoded for the web, and must cover every grid stop.
Nothing outside public/climb is touched. An existing public/climb is replaced only after the new one checks out.
"""
import argparse
import json
import os
import shutil
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(HERE, "..", "..", "public", "climb"))
MAX_UNITS = 7000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--stills", nargs="*", default=[])
    ap.add_argument("--grid", type=int, default=0, help="spacing of rest stops in progress units (0 = rest anywhere)")
    ap.add_argument("--still-width", type=int, default=1920)
    ap.add_argument("--still-quality", type=int, default=80)
    a = ap.parse_args()

    v = json.load(open(os.path.join(a.video, "video.json")))
    tmp = SITE + ".new"
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    os.makedirs(os.path.join(tmp, "stills"))
    manifest = {"frames": v["frames"], "fps": v["fps"], "width": v["width"], "height": v["height"], "sources": [], "stills": []}
    for src in v["sources"]:                                   # smallest first: the browser takes the first it can play
        path = os.path.join(a.video, src["file"])
        if os.path.getsize(path) != src["bytes"]:
            sys.exit("size mismatch for %s" % path)
        shutil.copy(path, os.path.join(tmp, src["file"]))
        manifest["sources"].append({"src": "climb/" + src["file"], "type": src["type"]})
    if not manifest["sources"]:
        sys.exit("no video sources")

    stills = {}                                                # units -> source path
    if a.stills:
        for d in a.stills:
            for name in sorted(os.listdir(d)):
                if not (name.startswith("u") and name.endswith(".jpg") and name[1:-4].isdigit()):
                    continue
                units = round(int(name[1:-4]) * MAX_UNITS / 1000)     # the job names stills by round(1000 u)
                if a.grid:
                    units = round(units / a.grid) * a.grid
                stills.setdefault(units, os.path.join(d, name))
    else:
        for s in v.get("stills", []):
            stills[int(s["units"])] = os.path.join(a.video, s["file"])
    total = 0
    for units in sorted(stills):
        im = Image.open(stills[units]).convert("RGB")
        if im.size[0] > a.still_width:
            im = im.resize((a.still_width, round(im.size[1] * a.still_width / im.size[0])), Image.LANCZOS)
        if abs(im.size[0] / im.size[1] - v["width"] / v["height"]) > 0.01:
            sys.exit("still %s has a different shape from the video" % stills[units])
        name = "u%04d.jpg" % units
        im.save(os.path.join(tmp, "stills", name), quality=a.still_quality, optimize=True, progressive=True)
        total += os.path.getsize(os.path.join(tmp, "stills", name))
        manifest["stills"].append({"units": units, "src": "climb/stills/" + name})
    if a.grid:
        stops = list(range(0, MAX_UNITS + 1, a.grid))
        missing = [u for u in stops if u not in stills]
        if missing:
            sys.exit("no still for %d of %d rest stops, first %s" % (len(missing), len(stops), missing[:8]))
        per_stop = (v["frames"] - 1) * a.grid / MAX_UNITS
        if abs(per_stop - round(per_stop)) > 1e-9:
            sys.exit("rest stops do not fall on whole video frames (%s frames per stop)" % per_stop)
        manifest["grid"] = a.grid
    with open(os.path.join(tmp, "climb.json"), "w") as f:
        json.dump(manifest, f, indent=1)

    old = SITE + ".old"
    if os.path.exists(old):
        shutil.rmtree(old)
    if os.path.exists(SITE):
        os.rename(SITE, old)
    os.rename(tmp, SITE)
    if os.path.exists(old):
        shutil.rmtree(old)
    vid = sum(os.path.getsize(os.path.join(SITE, s["src"].split("/", 1)[1])) for s in manifest["sources"])
    print("installed %s: %d frames @ %d fps %dx%d, %d source(s) %.1f MB, %d stills %.1f MB, grid %s" % (
        SITE, manifest["frames"], manifest["fps"], manifest["width"], manifest["height"], len(manifest["sources"]), vid / 1e6,
        len(manifest["stills"]), total / 1e6, manifest.get("grid")))


main()
