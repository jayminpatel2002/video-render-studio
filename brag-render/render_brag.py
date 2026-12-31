import functools
import http.server
import re
import subprocess
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

FPS = 60
BEAT = 60.0 / 128.0
TOTAL_DUR = 54 * BEAT
TOTAL_FRAMES = int(round(TOTAL_DUR * FPS))
BRAG_DIR = Path(__file__).resolve().parent
REPO_ROOT = BRAG_DIR.parent

def detect_scene_indices():
    py_file = REPO_ROOT / "build_aims_reel.py"
    target_beats = [
        "beat_03_aims_sms_popup",
        "beat_04_aims_home_balance",
        "beat_05_aims_borrow_lend",
        "beat_06_aims_analytics_ai",
        "beat_07_aims_outro",
    ]
    found = []
    if py_file.exists():
        text = py_file.read_text(encoding="utf-8", errors="ignore")
        for b in target_beats:
            pos = text.find(b)
            if pos != -1:
                m = re.search(r'["\']scene(?:_idx|_index)?["\']\s*:\s*(\d+)', text[pos:pos + 350])
                if m:
                    found.append(int(m.group(1)))
    if len(found) == 5:
        print(f"Detected exact AiMS scenes: {found}")
        return found
    html_file = REPO_ROOT / "aims_exact_app_reel.html"
    if html_file.exists():
        htext = html_file.read_text(encoding="utf-8", errors="ignore")
        nums = sorted({int(x) for m in re.findall(r'(?:sceneIdx|scene|idx)\s*===\s*(\d+)|case\s+(\d+)\s*:', htext) for x in m if x})
        if len(nums) >= 4:
            return nums[:5] + [nums[-1]] * max(0, 5 - len(nums))
    return [0, 1, 2, 3, 4]

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

def start_server():
    handler = functools.partial(QuietHandler, directory=str(REPO_ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, httpd.server_address[1]
def main():
    scene_ids = detect_scene_indices()
    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/brag-render/stage.html?scenes={','.join(map(str, scene_ids))}"
    print(f"Rendering {TOTAL_FRAMES} frames ({TOTAL_DUR:.2f}s @ {FPS}fps)")

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS), "-i", "-",
        "-i", str(BRAG_DIR / "soundtrack.wav"),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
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
        page.wait_for_timeout(400)

        for i in range(TOTAL_FRAMES):
            page.evaluate(f"window.renderBragFrame({(i / FPS):.6f})")
            proc.stdin.write(page.screenshot(type="jpeg", quality=96))
            if (i + 1) % 180 == 0 or i + 1 == TOTAL_FRAMES:
                print(f"Progress: {i + 1}/{TOTAL_FRAMES} ({(i + 1) * 100 // TOTAL_FRAMES}%)")
        browser.close()

    proc.stdin.close()
    ret = proc.wait()
    httpd.shutdown()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed with code {ret}")
    print("Done! Saved to brag-render/output.mp4")

if __name__ == "__main__":
    main()
