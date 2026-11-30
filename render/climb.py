#!/usr/bin/env python3
"""Runs the whole climb render as a queue of Kaggle jobs, two at a time (Kaggle's limit for GPU sessions).

  climb.py run      work through the queue until every job is done (safe to stop and start again)
  climb.py status   print where things stand

State lives in render/climb_state.json. A video job that runs out of time is followed automatically by
a job for the frames it did not reach. Nothing is deleted on Kaggle; each job is its own private notebook
so that the assembly job can read all their frames afterwards.
"""
import json
import os
import sys
import time
import traceback

import kj

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "climb_state.json")
FRAMES = 1541
VIDEO = {"res": (1280, 720), "spp": 64, "timeout": 10800}
STILL = {"res": (1920, 1080), "spp": 96, "timeout": 7200}
STOPS = 141                      # rest stops: every 50 progress units, 0..7000
FROZEN = os.path.join(HERE, "_frozen", "climb1")   # the scene code this climb is rendered from, copied when it started


def initial():
    cuts = [0, 385, 770, 1155, FRAMES]
    jobs = [{"type": "anim", "name": "v%d" % i, "slug": "olympus-video-%d" % i, "start": cuts[i], "end": cuts[i + 1],
             "status": "pending"} for i in range(4)]
    half = (STOPS + 1) // 2
    for tag, js in (("a", range(0, half)), ("b", range(half, STOPS))):
        jobs.append({"type": "stills", "name": "s" + tag, "slug": "olympus-stills-" + tag,
                     "stations": [round(j / (STOPS - 1), 6) for j in js], "status": "pending"})
    return {"jobs": jobs, "log": []}


def load():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return initial()


def save(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE)


def note(st, msg):
    line = "%s %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    st["log"].append(line)


def spec(job):
    base = {"asset_groups": kj.ALL_GROUPS.split(","), "core_step": 0.25, "backend": "OPTIX", "name": job["name"]}
    if job["type"] == "anim":
        w, h = VIDEO["res"]
        t = VIDEO["timeout"]
        base.update({"mode": "anim", "width": w, "height": h, "samples": VIDEO["spp"], "frames": FRAMES, "start": job["start"],
                     "end": job["end"], "step": 1, "shutter": 0.5, "blender_timeout_s": t - 480, "budget_s": t - 480 - 420})
        return base, t
    w, h = STILL["res"]
    t = STILL["timeout"]
    base.update({"mode": "stills", "width": w, "height": h, "samples": STILL["spp"], "stations": job["stations"],
                 "blender_timeout_s": t - 480})
    return base, t


def launch(st, job):
    j, timeout = spec(job)
    d = kj.build(job["name"], j, job["slug"], src_dir=FROZEN)
    try:
        kj.push(d, timeout)
    except SystemExit as e:                            # refused: both slots busy, quota, or the network. Try again next pass.
        msg = str(e).strip().splitlines()[-1][-200:]
        if "session count" not in msg and st.get("last_refusal") != msg:
            note(st, "push of %s refused: %s" % (job["name"], msg))
        st["last_refusal"] = msg
        return False
    job["status"] = "running"
    job["pushed"] = time.time()
    note(st, "pushed %s (%s)" % (job["name"], job["slug"]))
    return True


def settle(st, job, state):
    ok = kj.pull(job["name"], job["slug"])
    rp = os.path.join(HERE, "out", job["name"], "report.json")
    rep = json.load(open(rp)) if os.path.exists(rp) else {}
    job["kaggle"] = state
    job["wall_s"] = round(time.time() - job.get("pushed", time.time()))
    job["gpu_s"] = rep.get("total_s")
    if job["type"] == "anim":
        c = rep.get("steps", {}).get("collect")
        if not c:
            job["status"] = "failed"
            note(st, "%s FAILED with no frames: %s" % (job["name"], str(rep.get("error") or rep.get("render_error"))[-300:]))
            return
        job.update({"status": "done", "first": c["first"], "last": c["last"], "mean_s": c["mean_s"], "tar": c["tar"]})
        note(st, "%s done: frames %d-%d, %.1f s/frame, complete=%s" % (job["name"], c["first"], c["last"], c["mean_s"], c["complete"]))
        if not c["complete"]:
            n = sum(1 for x in st["jobs"] if x["name"].startswith(job["name"].split("r")[0] + "r"))
            name = "%sr%d" % (job["name"].split("r")[0], n + 1)
            st["jobs"].insert(st["jobs"].index(job) + 1, {"type": "anim", "name": name, "slug": "olympus-video-" + name[1:],
                                                          "start": c["next"], "end": job["end"], "status": "pending"})
            note(st, "queued %s for frames %d-%d" % (name, c["next"], job["end"] - 1))
    else:
        job["status"] = "done" if ok else "failed"
        note(st, "%s %s" % (job["name"], "done" if ok else "FAILED: " + str(rep.get("error"))[-300:]))


def run():
    st = load()
    while True:
        try:
            for job in st["jobs"]:
                if job["status"] == "running":
                    s = kj.status(job["slug"])
                    if s not in ("RUNNING", "QUEUED", "PENDING", "NEW", ""):
                        settle(st, job, s)
                        save(st)
            busy = sum(1 for j in st["jobs"] if j["status"] == "running")
            for job in st["jobs"]:
                if busy >= 2:
                    break
                if job["status"] == "pending":
                    if not launch(st, job):
                        break
                    busy += 1
                    save(st)
            if all(j["status"] in ("done", "failed") for j in st["jobs"]):
                note(st, "queue finished: %s" % ", ".join("%s=%s" % (j["name"], j["status"]) for j in st["jobs"]))
                save(st)
                return 0
        except Exception:                               # a dropped connection must not end a run that takes hours
            note(st, "pass failed, will retry: %s" % traceback.format_exc().strip().splitlines()[-1])
        save(st)
        time.sleep(75)


def status():
    st = load()
    for j in st["jobs"]:
        what = "frames %d-%d" % (j["start"], j["end"] - 1) if j["type"] == "anim" else "%d stills" % len(j["stations"])
        extra = ""
        if j["status"] == "done" and j["type"] == "anim":
            extra = "  got %d-%d at %.1f s/frame" % (j["first"], j["last"], j["mean_s"])
        if j["status"] == "running":
            extra = "  %s, %d min since push" % (kj.status(j["slug"]), (time.time() - j["pushed"]) / 60)
        print("%-5s %-22s %-18s %-8s%s" % (j["name"], j["slug"], what, j["status"], extra))
    print("gpu session time in finished jobs: %.2f h" % (sum(j.get("gpu_s") or 0 for j in st["jobs"]) / 3600))


if __name__ == "__main__":
    sys.exit(run() if sys.argv[1:] == ["run"] else status())
