#!/usr/bin/env python3
# Asset fetcher for Krillion's Olympus scene.
# Source: polyhaven.com — all assets CC0 licence.
# Uses curl via subprocess because Python urllib fails SSL verification on this machine.
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(__file__), '..')
OUT = os.path.join(ROOT, 'public', 'assets')

TEX_SETS = ['marble_01', 'aerial_grass_rock', 'cliff_side', 'rock_face', 'snow_02']
TEX_MAPS = ['diff', 'nor_gl', 'arm']
SKIES = ['qwantani_dawn_puresky', 'kloofendal_48d_partly_cloudy_puresky', 'qwantani_night_puresky']
MODELS = ['marble_bust_01', 'boulder_01']


def curl(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        print('skip', os.path.relpath(dest, ROOT))
        return True
    r = subprocess.run(['curl', '-sfL', '--retry', '3', '-o', dest, url], capture_output=True)
    if r.returncode != 0:
        print('FAIL', url, r.stderr.decode()[:200])
        return False
    print('ok  ', os.path.relpath(dest, ROOT), os.path.getsize(dest) // 1024, 'KB')
    return True


def main():
    fails = 0
    # PBR texture sets
    for t in TEX_SETS:
        for m in TEX_MAPS:
            url = f'https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/{t}/{t}_{m}_1k.jpg'
            if not curl(url, os.path.join(OUT, 'tex', f'{t}_{m}_1k.jpg')):
                fails += 1
    # HDRs for lighting
    for s in SKIES:
        url = f'https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/{s}_1k.hdr'
        if not curl(url, os.path.join(OUT, 'hdr', f'{s}_1k.hdr')):
            fails += 1
    # tonemapped sky JPGs, downscaled to 4k
    for s in SKIES:
        final = os.path.join(OUT, 'sky', f'{s}_4k.jpg')
        if os.path.exists(final) and os.path.getsize(final) > 0:
            print('skip', os.path.relpath(final, ROOT))
            continue
        url = f'https://dl.polyhaven.org/file/ph-assets/HDRIs/extra/Tonemapped%20JPG/{s}.jpg'
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tf:
            tmp = tf.name
        if not curl(url, tmp):
            fails += 1
            continue
        os.makedirs(os.path.dirname(final), exist_ok=True)
        try:
            from PIL import Image
            im = Image.open(tmp)
            im = im.convert('RGB').resize((4096, 2048), Image.LANCZOS)
            im.save(final, 'JPEG', quality=82)
        except Exception as e:
            print('PIL failed, falling back to sips:', e)
            subprocess.run(['sips', '-Z', '4096', '-s', 'format', 'jpeg', '-s', 'formatOptions', '82', tmp, '--out', final], capture_output=True)
        os.unlink(tmp)
        print('ok  ', os.path.relpath(final, ROOT), os.path.getsize(final) // 1024, 'KB')
    # glTF models + referenced uris
    for m in MODELS:
        url = f'https://dl.polyhaven.org/file/ph-assets/Models/gltf/1k/{m}/{m}_1k.gltf'
        dest = os.path.join(OUT, 'models', m, f'{m}_1k.gltf')
        if not curl(url, dest):
            fails += 1
            continue
        try:
            with open(dest) as f:
                gltf = json.load(f)
            base = os.path.dirname(url)
            for section in ('buffers', 'images'):
                for entry in gltf.get(section, []):
                    uri = entry.get('uri')
                    if not uri or uri.startswith('data:'):
                        continue
                    if section == 'images':
                        # server layout: ph-assets/Models/jpg/1k/<id>/<filename> (no textures/ subdir)
                        fname = uri.split('/')[-1]
                        u2 = f'https://dl.polyhaven.org/file/ph-assets/Models/jpg/1k/{m}/{fname}'
                    else:
                        u2 = f'{base}/{uri}'
                    d2 = os.path.join(os.path.dirname(dest), uri)
                    if not curl(u2, d2):
                        fails += 1
        except Exception as e:
            print('FAIL parsing gltf', m, e)
            fails += 1
    print('DONE', 'fails:', fails)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
