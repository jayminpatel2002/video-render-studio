import json, wave, subprocess
import numpy as np
from pathlib import Path
from playwright.sync_api import sync_playwright

meta = json.loads(Path("build/meta.json").read_text(encoding="utf-8"))
duration = max(5.0, float(meta.get("duration", 34.0)))
fps = 60
total_frames = int(duration * fps)

# Extract per-frame speech amplitude envelope (0.0 -> 1.0) from voiceover.wav for realistic mascot lip-sync
def compute_speech_envelope(wav_path, n_frames):
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_ch = wf.getnchannels()
            raw = wf.readframes(wf.getnframes())
            pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
            if n_ch > 1:
                pcm = pcm.reshape(-1, n_ch).mean(axis=1)
        if len(pcm) == 0:
            return [0.0] * n_frames
        chunk = max(1, len(pcm) // n_frames)
        rms = []
        for i in range(n_frames):
            seg = pcm[i * chunk : (i + 1) * chunk]
            rms.append(float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0)
        arr = np.array(rms, dtype=np.float32)
        p95 = float(np.percentile(arr, 95)) + 1e-5
        arr = np.clip(arr / p95, 0.0, 1.0)
        # Smooth slightly for natural jaw motion
        kernel = np.array([0.2, 0.6, 0.2], dtype=np.float32)
        arr = np.convolve(arr, kernel, mode="same")
        return [round(float(x), 3) for x in arr]
    except Exception as e:
        print("[LipSync] Fallback envelope:", e)
        return [0.35] * n_frames

amp_env = compute_speech_envelope("build/voiceover.wav", total_frames)

pix_ny = sorted(Path("build/pix_ny").glob("f_*.jpg")) if Path("build/pix_ny").exists() else []
pix_fin = sorted(Path("build/pix_fin").glob("f_*.jpg")) if Path("build/pix_fin").exists() else []
ny_uris = [p.resolve().as_uri() for p in pix_ny]
fin_uris = [p.resolve().as_uri() for p in pix_fin]

html_url = Path("scenes/newyear_2027_reel.html").resolve().as_uri()
audio_path = "build/final_audio.wav" if Path("build/final_audio.wav").exists() else "build/voiceover.wav"
out_mp4 = "build/AiMS_NewYear_2027_Reel.mp4"

print(f"Rendering {total_frames} frames ({duration:.2f}s @ {fps}fps) | Pixabay NY:{len(ny_uris)} Fin:{len(fin_uris)}")

ffmpeg = subprocess.Popen([
    "ffmpeg", "-y",
    "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
    "-i", audio_path,
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "18",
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
        amp = amp_env[i]
        ny_src = ny_uris[(i // 2) % len(ny_uris)] if ny_uris else ""
        fin_src = fin_uris[(i // 2) % len(fin_uris)] if fin_uris else ""
        page.evaluate(
            "([p, t, amp, ny, fin]) => window.setFrame(p, t, amp, ny, fin)",
            [progress, t_sec, amp, ny_src, fin_src]
        )
        jpg_bytes = page.screenshot(type="jpeg", quality=92)
        ffmpeg.stdin.write(jpg_bytes)
    browser.close()

ffmpeg.stdin.close()
ret = ffmpeg.wait()
if ret != 0:
    raise RuntimeError(f"FFmpeg failed with exit code {ret}")
print(f"DONE: {out_mp4}")
