import json, os, sys, pathlib, subprocess, textwrap
import requests

WORK = pathlib.Path(".")
OUT = WORK / "out"
IMG = OUT / "images"
OUT.mkdir(parents=True, exist_ok=True)
IMG.mkdir(parents=True, exist_ok=True)

def sh(cmd):
    r = subprocess.run(cmd, shell=True)
    if r.returncode != 0:
        raise SystemExit(f"Command failed: {cmd}")

def wikimedia_thumb_url(query: str):
    api = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": 5,
        "gsrnamespace": 6,
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": 1080
    }
    r = requests.get(api, params=params, timeout=60)

if r.status_code != 200:
    return None

try:
    data = r.json()
except:
    return None
    pages = (data.get("query") or {}).get("pages") or {}
    for _, p in pages.items():
        ii = (p.get("imageinfo") or [])
        if ii and ii[0].get("thumburl"):
            return ii[0]["thumburl"]
        if ii and ii[0].get("url"):
            return ii[0]["url"]
    return None

payload = json.loads(sys.argv[1])
scenes = payload["scene_plan"]  # [{id, query, duration_sec, caption}]
title = payload.get("topic", "Bilinmeyen Olay")

# 1) Download images
inputs = []
for i, s in enumerate(scenes, start=1):
    q = s.get("query") or "tarih eski fotoğraf"
    url = wikimedia_thumb_url(q) or wikimedia_thumb_url("history old photo")
    img_path = IMG / f"scene_{i:02d}.jpg"
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    img_path.write_bytes(r.content)
    dur = int(s.get("duration_sec", 6))
    inputs.append((img_path, dur))

# 2) Build ffmpeg concat (image loops)
# Create per-scene video segments then concat
SEG = OUT / "segs"
SEG.mkdir(parents=True, exist_ok=True)
seg_files = []

for idx, (img_path, dur) in enumerate(inputs, start=1):
    seg = SEG / f"seg_{idx:02d}.mp4"
    # scale/crop to 1080x1920 (Shorts)
    cmd = f"""
    ffmpeg -y -loop 1 -t {dur} -i "{img_path}" \
      -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p" \
      -r 30 -c:v libx264 -pix_fmt yuv420p "{seg}"
    """
    sh(" ".join(cmd.split()))
    seg_files.append(seg)

concat_list = OUT / "concat.txt"
concat_list.write_text("\n".join([f"file '{p.as_posix()}'" for p in seg_files]) + "\n")

# 3) Concat to final
final = OUT / "final.mp4"
sh(f'ffmpeg -y -f concat -safe 0 -i "{concat_list}" -c copy "{final}"')

print(f"Rendered: {final}")
