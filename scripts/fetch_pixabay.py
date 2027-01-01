import os, json, subprocess, urllib.request, urllib.parse
from pathlib import Path

API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
META_PATH = Path("build/meta.json")
duration = 30.0
if META_PATH.exists():
    try:
        duration = float(json.loads(META_PATH.read_text()).get("duration", 30.0))
    except Exception:
        pass

def fetch_and_extract(query, out_dir, target_sec):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not API_KEY:
        print(f"[Pixabay] No API key set, using procedural canvas fallback for '{query}'.")
        return 0

    url = (
        "https://pixabay.com/api/videos/?"
        + urllib.parse.urlencode({"key": API_KEY, "q": query, "per_page": 8, "safesearch": "true"})
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AiMS-Studio/1.0"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        hits = data.get("hits", [])
        if not hits:
            print(f"[Pixabay] No video hits for '{query}'")
            return 0

        # Prefer medium/small HD stream for fast cloud download
        vid_url = None
        for h in hits:
            vids = h.get("videos", {})
            for tier in ("medium", "large", "small", "tiny"):
                u = vids.get(tier, {}).get("url")
                if u:
                    vid_url = u
                    break
            if vid_url:
                break

        if not vid_url:
            return 0

        raw_mp4 = out_dir / "raw.mp4"
        print(f"[Pixabay] Downloading '{query}' clip...")
        req_v = urllib.request.Request(vid_url, headers={"User-Agent": "AiMS-Studio/1.0"})
        with urllib.request.urlopen(req_v, timeout=60) as r, open(raw_mp4, "wb") as f:
            f.write(r.read())

        # Extract cropped 1080x1920 30fps JPEG frames for deterministic zero-lag playback
        cmd = [
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(raw_mp4),
            "-t", f"{target_sec + 1.0:.2f}",
            "-vf", "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.08:contrast=1.08",
            "-q:v", "4",
            str(out_dir / "f_%04d.jpg")
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        frames = sorted(out_dir.glob("f_*.jpg"))
        print(f"[Pixabay] Extracted {len(frames)} frames for '{query}'")
        return len(frames)
    except Exception as e:
        print(f"[Pixabay] Fallback for '{query}' due to: {e}")
        return 0

ny_count = fetch_and_extract("fireworks night celebration", "build/pix_ny", duration * 0.28)
fin_count = fetch_and_extract("smartphone payment finance", "build/pix_fin", duration * 0.30)

pix_meta = {"ny_frames": ny_count, "fin_frames": fin_count}
Path("build/pix_meta.json").write_text(json.dumps(pix_meta, indent=2))
print("[Pixabay] Done:", pix_meta)
