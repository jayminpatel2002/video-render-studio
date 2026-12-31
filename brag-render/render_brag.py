import functools
import http.server
import json
import os
import subprocess
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

FPS = int(os.environ.get("FPS", "60"))
BRAG_DIR = Path(__file__).resolve().parent


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=str(BRAG_DIR))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, httpd.server_address[1]


def main():
    tl_path = BRAG_DIR / "timeline.json"
    if not tl_path.exists():
        raise FileNotFoundError("timeline.json missing! Run mix_audio.py first.")
    timeline = json.loads(tl_path.read_text(encoding="utf-8"))
    total_dur = float(timeline["duration"])
    total_frames = int(round(total_dur * FPS))

    audio_path = BRAG_DIR / "mixed_audio.wav"
    if not audio_path.exists():
        raise FileNotFoundError("mixed_audio.wav missing! Run mix_audio.py first.")

    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/stage.html"
    print(f"Rendering {total_frames} frames ({total_dur:.2f}s @ {FPS}fps) -> brag-render/output.mp4")

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS), "-i", "-",
        "-i", str(audio_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k",
        "-shortest", "-movflags", "+faststart",
        str(BRAG_DIR / "output.mp4"),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page.goto(url, wait_until="networkidle")
        page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
        page.evaluate("(tl) => window.setTimeline(tl)", timeline)
        page.wait_for_timeout(300)

        for i in range(total_frames):
            t = i / FPS
            page.evaluate(f"window.renderBragFrame({t:.6f})")
            jpg = page.screenshot(type="jpeg", quality=96)
            proc.stdin.write(jpg)
            if (i + 1) % (FPS * 3) == 0 or i + 1 == total_frames:
                pct = (i + 1) * 100 // total_frames
                print(f"Render progress: {i + 1}/{total_frames} frames ({pct}%)")

        browser.close()

    proc.stdin.close()
    ret = proc.wait()
    httpd.shutdown()
    if ret != 0:
        raise RuntimeError(f"FFmpeg exited with code {ret}")
    print("SUCCESS: Final video saved to brag-render/output.mp4")


if __name__ == "__main__":
    main()
