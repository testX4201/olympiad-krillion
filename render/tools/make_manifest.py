"""Builds render/olympus/manifest.json: every remote file the render needs, pinned by URL, size and md5.

Sources: Poly Haven (polyhaven.com, CC0) via its public API, and NASA SVS "Deep Star Maps 2020"
(public domain). Run locally; the Kaggle job only ever downloads what this file lists and
verifies each file against it.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "olympus", "manifest.json")
CACHE = "/tmp/ph_api_cache"
os.makedirs(CACHE, exist_ok=True)

HDRIS = {"syferfontein_6d_clear_puresky": "8k", "qwantani_dusk_2_puresky": "8k"}
TEXTURES = {  # id -> resolution
    "rocky_terrain_02": "4k", "aerial_grass_rock": "4k", "forrest_ground_01": "4k",
    "gray_rocks": "4k", "rocks_ground_01": "4k",
    "marble_cliff_01": "4k", "marble_cliff_04": "4k", "rock_boulder_dry": "4k", "marble_rock_01": "4k",
    "snow_02": "4k", "snow_field_aerial": "4k",
    "white_sandstone_blocks_02": "4k", "large_sandstone_blocks_01": "4k", "white_rough_plaster": "4k",
    "marble_01": "4k",
}
TEX_MAPS = {"Diffuse": ("diff", ["jpg"]), "Rough": ("rough", ["jpg"]), "nor_gl": ("nor", ["jpg"]),
            "Displacement": ("disp", ["png", "jpg"])}
MODELS = {  # id -> (texture resolution, group)
    "mountainside": ("2k", "rocks"), "rock_face_01": ("2k", "rocks"), "rock_face_02": ("2k", "rocks"),
    "namaqualand_cliff_01": ("2k", "rocks"), "namaqualand_cliff_02": ("2k", "rocks"),
    "boulder_01": ("2k", "rocks"), "namaqualand_boulder_03": ("2k", "rocks"),
    "namaqualand_boulder_04": ("2k", "rocks"), "namaqualand_boulder_05": ("2k", "rocks"),
    "namaqualand_boulder_06": ("2k", "rocks"), "rock_07": ("2k", "rocks"), "rock_09": ("2k", "rocks"),
    "stone_01": ("2k", "rocks"), "rock_moss_set_01": ("2k", "rocks"), "rock_moss_set_02": ("2k", "rocks"),
    "namaqualand_rocks_01": ("2k", "rocks"),
    "island_tree_01": ("2k", "plants"), "island_tree_02": ("2k", "plants"),
    "fir_sapling": ("2k", "plants"), "pine_sapling_small": ("2k", "plants"),
    "searsia_burchellii": ("2k", "plants"), "searsia_lucida": ("2k", "plants"),
    "othonna_cerarioides": ("2k", "plants"), "shrub_02": ("2k", "plants"), "shrub_03": ("2k", "plants"),
    "shrub_04": ("2k", "plants"), "wild_rooibos_bush": ("2k", "plants"),
    "grass_medium_01": ("2k", "plants"), "grass_medium_02": ("2k", "plants"),
    "marble_bust_01": ("4k", "props"), "horse_statue_01": ("4k", "props"),
    "stone_fire_pit": ("2k", "props"), "brass_goblets": ("2k", "props"),
}


def api(path):
    cache = os.path.join(CACHE, path.replace("/", "_") + ".json")
    if not os.path.exists(cache):
        r = subprocess.run(["curl", "-sS", "--fail", "-A", "olympiad-krillion-render/0.1",
                            "https://api.polyhaven.com/" + path, "-o", cache])
        if r.returncode != 0:
            raise SystemExit("API request failed: " + path)
    with open(cache) as f:
        return json.load(f)


files = []


def add(group, dest, entry, asset):
    if not entry.get("md5") or not entry.get("size"):
        raise SystemExit("no md5/size for %s" % dest)
    files.append({"group": group, "asset": asset, "dest": dest, "url": entry["url"],
                  "size": int(entry["size"]), "md5": entry["md5"]})


for hid, res in HDRIS.items():
    f = api("files/" + hid)["hdri"][res]
    e = f.get("exr") or f["hdr"]
    ext = "exr" if "exr" in f else "hdr"
    add("sky", "sky/%s.%s" % (hid, ext), e, hid)

for tid, res in TEXTURES.items():
    f = api("files/" + tid)
    for key, (short, exts) in TEX_MAPS.items():
        if key not in f or res not in f[key]:
            raise SystemExit("texture %s lacks %s at %s" % (tid, key, res))
        ext = next((x for x in exts if x in f[key][res]), None)
        if ext is None:
            raise SystemExit("texture %s %s has none of %s" % (tid, key, exts))
        add("tex", "tex/%s/%s.%s" % (tid, short, ext), f[key][res][ext], tid)

for mid, (res, group) in MODELS.items():
    g = api("files/" + mid)["gltf"][res]["gltf"]
    add(group, "models/%s/%s.gltf" % (mid, mid), g, mid)
    for rel, e in g.get("include", {}).items():
        if ".." in rel or rel.startswith("/"):
            raise SystemExit("unsafe include path %r in %s" % (rel, mid))
        add(group, "models/%s/%s" % (mid, rel), e, mid)

# NASA SVS Deep Star Maps 2020 (public domain). No md5 published, so pin the size.
files.append({"group": "sky", "asset": "starmap_2020", "dest": "sky/starmap_2020_4k.exr",
              "url": "https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/starmap_2020_4k.exr",
              "size": 35997085, "md5": None})

# GFS Didot (Greek Font Society, SIL Open Font License) for the inscriptions.
files.append({"group": "props", "asset": "gfs_didot", "dest": "fonts/GFSDidot-Regular.ttf",
              "url": "https://raw.githubusercontent.com/google/fonts/main/ofl/gfsdidot/GFSDidot-Regular.ttf",
              "size": 191168, "md5": "c20fd806b03248c461f2f28b47461e52"})

dests = [f["dest"] for f in files]
if len(dests) != len(set(dests)):
    raise SystemExit("duplicate destination paths in manifest")
manifest = {"license": "Poly Haven assets: CC0. NASA SVS star map: public domain. GFS Didot font: SIL Open Font License.", "files": files}
with open(OUT, "w") as f:
    json.dump(manifest, f, indent=1, sort_keys=True)
by = {}
for x in files:
    b = by.setdefault(x["group"], [0, 0])
    b[0] += 1
    b[1] += x["size"]
for g, (n, s) in sorted(by.items()):
    print("%-7s %4d files %8.1f MB" % (g, n, s / 1e6))
print("total   %4d files %8.1f MB -> %s" % (len(files), sum(x["size"] for x in files) / 1e6, os.path.normpath(OUT)))
