"""Render the 1920x1080 centered Mount Olympus climb on Modal (parallel GPUs + FFmpeg encode).

Usage:
  modal run render/modal_render.py                 # full 1,541-frame render + encode + pull to public/climb/
  modal run render/modal_render.py --test-only     # 3-frame smoke test (frames 0, 770, 1540) to verify speed/cost first
  modal run render/modal_render.py --encode-only   # re-encode & pull from already-rendered frames on Modal Volume
"""
import json
import os
import subprocess
import time
from pathlib import Path

import modal

APP_NAME = "olympus-1080p-render"
VOL_NAME = "olympus-1080p-vol"
BLEND_URL = "https://github.com/testX4201/olympiad-krillion/releases/download/render-blend-v1/olympus_1080p_centered.blend"
BLEND_FILE = "/vol/olympus_1080p_centered.blend"
FRAMES_DIR = "/vol/frames"
OUT_DIR = "/vol/out"
BLENDER_URL = "https://download.blender.org/release/Blender4.5/blender-4.5.16-linux-x64.tar.xz"
TOTAL_FRAMES = 1541
CHUNK_SIZE = 75  # 21 parallel L4 chunks (~17 min wall-clock, ~$4.75 total)

app = modal.App(APP_NAME)
vol = modal.Volume.from_name(VOL_NAME, create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install(
        "curl",
        "xz-utils",
        "ffmpeg",
        "libx11-6",
        "libxxf86vm1",
        "libxfixes3",
        "libxi6",
        "libxkbcommon0",
        "libsm6",
        "libgl1",
        "libglu1-mesa",
        "libgomp1",
    )
    .pip_install("Pillow")
    .run_commands(
        f"curl -fL {BLENDER_URL} -o /tmp/blender.tar.xz",
        "mkdir -p /opt/blender && tar -xf /tmp/blender.tar.xz -C /opt/blender --strip-components=1",
        "rm /tmp/blender.tar.xz",
        "/opt/blender/blender --version",
    )
)


@app.function(image=image, volumes={"/vol": vol}, timeout=1800, cpu=2.0)
def stage_blend(url: str = BLEND_URL) -> dict:
    """Download the packed .blend onto the Modal Volume once (skipped if already present)."""
    os.makedirs(FRAMES_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(BLEND_FILE) and os.path.getsize(BLEND_FILE) > 1_000_000_000:
        return {"cached": True, "bytes": os.path.getsize(BLEND_FILE)}
    t0 = time.time()
    tmp = BLEND_FILE + ".part"
    subprocess.run(["curl", "-fL", "--retry", "3", url, "-o", tmp], check=True)
    os.replace(tmp, BLEND_FILE)
    vol.commit()
    return {"cached": False, "bytes": os.path.getsize(BLEND_FILE), "seconds": round(time.time() - t0, 1)}


@app.function(
    image=image,
    gpu="L4",
    volumes={"/vol": vol},
    timeout=3600,
    max_containers=36,
)
def render_frames(frame_indices: list[int], samples: int = 64) -> dict:
    """Render a batch of frames in a single Blender process (persistent BVH across frames)."""
    os.makedirs(FRAMES_DIR, exist_ok=True)
    vol.reload()
    missing = [k for k in frame_indices if not os.path.exists(f"{FRAMES_DIR}/f{k:05d}.png")]
    if not missing:
        return {"rendered": 0, "skipped": len(frame_indices), "seconds": 0.0}

    script = f"""
import bpy, os, time

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = {samples}
scene.render.use_persistent_data = True
scene.render.use_motion_blur = False
scene.render.image_settings.file_format = "PNG"

prefs = bpy.context.preferences.addons["cycles"].preferences
used = []
for kind in ("OPTIX", "CUDA"):
    prefs.compute_device_type = kind
    prefs.refresh_devices()
    used = []
    for d in prefs.devices:
        d.use = (d.type == kind)
        if d.use:
            used.append(d.name)
    if used:
        print("CYCLES_BACKEND", kind, used, flush=True)
        break
if not used:
    raise RuntimeError("No GPU device visible to Cycles")

frames = {missing!r}
t0 = time.time()
for i, k in enumerate(frames):
    out = f"{FRAMES_DIR}/f{{k:05d}}.png"
    tmp = f"{FRAMES_DIR}/.tmp_f{{k:05d}}.png"
    scene.frame_set(k)
    scene.render.filepath = tmp
    ft0 = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(tmp, out)
    if i == 0 or (i + 1) % 10 == 0 or i == len(frames) - 1:
        print(f"FRAME {{k}} ({{i+1}}/{{len(frames)}}) {{time.time()-ft0:.2f}}s", flush=True)
print(f"CHUNK_DONE {{len(frames)}} in {{time.time()-t0:.1f}}s", flush=True)
"""
    script_path = "/tmp/render_chunk.py"
    with open(script_path, "w") as f:
        f.write(script)

    t0 = time.time()
    proc = subprocess.run(
        ["/opt/blender/blender", "-b", BLEND_FILE, "--python", script_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Blender failed (rc={proc.returncode}):\n" + proc.stdout[-3000:])
    vol.commit()
    dt = round(time.time() - t0, 1)
    return {
        "rendered": len(missing),
        "skipped": len(frame_indices) - len(missing),
        "seconds": dt,
        "sec_per_frame": round(dt / max(1, len(missing)), 2),
        "tail": proc.stdout.splitlines()[-5:],
    }


@app.function(image=image, volumes={"/vol": vol}, timeout=3600, cpu=8.0, memory=16384)
def encode_and_pack() -> dict:
    """Verify all 1,541 frames, encode crisp 1080p H.264 + AV1, and extract 141 rest stills."""
    import tarfile
    from PIL import Image

    vol.reload()
    missing = [k for k in range(TOTAL_FRAMES) if not os.path.exists(f"{FRAMES_DIR}/f{k:05d}.png")]
    if missing:
        raise RuntimeError(f"Missing {len(missing)} frames, first few: {missing[:10]}")

    os.makedirs(OUT_DIR, exist_ok=True)
    h264_path = f"{OUT_DIR}/climb-h264.mp4"
    av1_path = f"{OUT_DIR}/climb-av1.mp4"

    # Crisp 1080p H.264 (CRF 18, keyint 30 for instant scrubbing, faststart)
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", "30",
            "-i", f"{FRAMES_DIR}/f%05d.png",
            "-c:v", "libx264",
            "-profile:v", "high",
            "-level", "4.1",
            "-preset", "slow",
            "-crf", "18",
            "-g", "30",
            "-keyint_min", "30",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            h264_path,
        ],
        check=True,
    )

    # Extract 141 matching 1080p rest stills (u0000..u7000, grid 50) directly from zero-blur frames
    stills_tar = f"{OUT_DIR}/stills.tar"
    with tarfile.open(stills_tar, "w") as tar:
        for units in range(0, 7001, 50):
            k = round((units / 7000.0) * (TOTAL_FRAMES - 1))
            im = Image.open(f"{FRAMES_DIR}/f{k:05d}.png").convert("RGB")
            jpg_tmp = f"/tmp/u{units:04d}.jpg"
            im.save(jpg_tmp, quality=93, subsampling=0)
            tar.add(jpg_tmp, arcname=f"u{units:04d}.jpg")
            os.remove(jpg_tmp)

    # Optional AV1 (SVT-AV1 if compiled into Debian ffmpeg)
    av1_ok = False
    try:
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-framerate", "30",
                "-i", f"{FRAMES_DIR}/f%05d.png",
                "-c:v", "libsvtav1",
                "-preset", "6",
                "-crf", "26",
                "-g", "30",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                av1_path,
            ],
            check=True,
        )
        av1_ok = True
    except Exception as e:
        print("SVT-AV1 skipped:", e, flush=True)

    vol.commit()
    return {
        "h264_mb": round(os.path.getsize(h264_path) / (1024 * 1024), 2),
        "av1_mb": round(os.path.getsize(av1_path) / (1024 * 1024), 2) if av1_ok else None,
        "stills_mb": round(os.path.getsize(stills_tar) / (1024 * 1024), 2),
        "av1_ok": av1_ok,
    }


@app.local_entrypoint()
def main(test_only: bool = False, encode_only: bool = False, samples: int = 64):
    print("1) Staging .blend on Modal Volume...")
    st = stage_blend.remote()
    print("   staged:", st)

    if test_only:
        print("2) Running 3-frame smoke test (frames 0, 770, 1540) on L4...")
        res = render_frames.remote([0, 770, 1540], samples=samples)
        print("   smoke test:", res)
        return

    if not encode_only:
        chunks = [list(range(i, min(i + CHUNK_SIZE, TOTAL_FRAMES))) for i in range(0, TOTAL_FRAMES, CHUNK_SIZE)]
        print(f"2) Rendering {TOTAL_FRAMES} frames across {len(chunks)} parallel L4 chunks ({CHUNK_SIZE} frames/chunk)...")
        t0 = time.time()
        total_rendered = 0
        for idx, res in enumerate(render_frames.map(chunks, kwargs={"samples": samples})):
            total_rendered += res["rendered"]
            print(f"   chunk {idx+1}/{len(chunks)}: rendered={res['rendered']} skipped={res['skipped']} ({res['seconds']}s, {res.get('sec_per_frame', 0)}s/f)")
        print(f"   all chunks done in {time.time()-t0:.1f}s ({total_rendered} frames rendered)")

    print("3) Encoding 1080p video + 141 rest stills...")
    enc = encode_and_pack.remote()
    print("   encoded:", enc)

    print("4) Pulling outputs into public/climb/...")
    climb_dir = Path("public/climb")
    stills_dir = climb_dir / "stills"
    stills_dir.mkdir(parents=True, exist_ok=True)

    for remote_name in (["climb-h264.mp4", "stills.tar"] + (["climb-av1.mp4"] if enc["av1_ok"] else [])):
        local_path = climb_dir / remote_name
        with open(local_path, "wb") as f:
            for chunk in vol.read_file(f"out/{remote_name}"):
                f.write(chunk)
        print(f"   downloaded {local_path} ({local_path.stat().st_size / (1024*1024):.2f} MB)")

    import tarfile
    tar_path = climb_dir / "stills.tar"
    with tarfile.open(tar_path, "r") as tar:
        tar.extractall(stills_dir)
    tar_path.unlink()

    sources = [{"src": "climb/climb-h264.mp4", "type": 'video/mp4; codecs="avc1.640029"'}]
    if enc["av1_ok"]:
        sources.append({"src": "climb/climb-av1.mp4", "type": 'video/mp4; codecs="av01.0.08M.08"'})

    manifest = {
        "frames": TOTAL_FRAMES,
        "fps": 30,
        "width": 1920,
        "height": 1080,
        "sources": sources,
        "stills": [{"units": u, "src": f"climb/stills/u{u:04d}.jpg"} for u in range(0, 7001, 50)],
        "grid": 50,
    }
    (climb_dir / "climb.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print("DONE! Updated public/climb/ with 1920x1080 video + 141 matching stills + climb.json.")
