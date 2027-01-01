import json, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

meta = json.loads(Path("build/meta.json").read_text(encoding="utf-8"))
duration = max(5.0, float(meta.get("duration", 30.0)))
fps = 30
total_frames = int(duration * fps)
html_url = Path("scenes/newyear_2027_reel.html").resolve().as_uri()
out_mp4 = "build/AiMS_NewYear_2027_Reel.mp4"

print(f"Rendering {total_frames} frames ({duration:.2f}s @ {fps}fps)...")

ffmpeg = subprocess.Popen([
    "ffmpeg", "-y",
    "-f", "image2pipe", "-vcodec", "png", "-r", str(fps), "-i", "-",
    "-i", "build/voiceover.wav",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "18",
    "-c:a", "aac", "-b:a", "192k", "-shortest",
    out_mp4
], stdin=subprocess.PIPE)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1080, "height": 1920})
    page.goto(html_url, wait_until="networkidle")
    for i in range(total_frames):
        progress = i / max(1, total_frames - 1)
        page.evaluate("val => window.setProgress(val)", progress)
        png_bytes = page.screenshot(type="png")
        ffmpeg.stdin.write(png_bytes)
    browser.close()

ffmpeg.stdin.close()
ret = ffmpeg.wait()
if ret != 0:
    raise RuntimeError(f"FFmpeg failed with exit code {ret}")
print(f"DONE: {out_mp4}")
