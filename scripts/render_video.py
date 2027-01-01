import json, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

meta = json.loads(Path("build/meta.json").read_text(encoding="utf-8"))
duration = max(5.0, float(meta.get("duration", 30.0)))
fps = 60
total_frames = int(duration * fps)

pix_ny = sorted(Path("build/pix_ny").glob("f_*.jpg")) if Path("build/pix_ny").exists() else []
ny_uris = [p.resolve().as_uri() for p in pix_ny]

html_url = Path("scenes/newyear_2027_reel.html").resolve().as_uri()
audio_path = "build/final_audio.wav" if Path("build/final_audio.wav").exists() else "build/voiceover.wav"
out_mp4 = "build/AiMS_NewYear_2027_Reel.mp4"

print(f"[Render v5] {total_frames} frames ({duration:.2f}s @ {fps}fps) | Pixabay NY:{len(ny_uris)}")

ffmpeg = subprocess.Popen([
    "ffmpeg", "-y",
    "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
    "-i", audio_path,
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "17",
    "-c:a", "aac", "-b:a", "192k", "-shortest",
    out_mp4
], stdin=subprocess.PIPE)

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--allow-file-access-from-files"])
    page = browser.new_page(viewport={"width": 1080, "height": 1920})
    page.goto(html_url, wait_until="networkidle")
    for i in range(total_frames):
        progress = i / max(1, total_frames - 1)
        t_sec = i / fps
        ny_src = ny_uris[(i // 2) % len(ny_uris)] if ny_uris else ""
        page.evaluate("([p, t, ny]) => window.setFrame(p, t, ny)", [progress, t_sec, ny_src])
        jpg_bytes = page.screenshot(type="jpeg", quality=93)
        ffmpeg.stdin.write(jpg_bytes)
    browser.close()

ffmpeg.stdin.close()
ret = ffmpeg.wait()
if ret != 0:
    raise RuntimeError(f"FFmpeg failed with exit code {ret}")
print(f"DONE: {out_mp4}")
