import json, wave, subprocess
import numpy as np
from pathlib import Path
from playwright.sync_api import sync_playwright

meta = json.loads(Path("build/meta.json").read_text(encoding="utf-8"))
# 24s minimum for rich visual TV-ad storytelling even with minimal voiceover
duration = max(24.0, float(meta.get("duration", 24.0)) + 2.0)
fps = 60
total_frames = int(duration * fps)

def compute_speech_envelope(wav_path, n_frames, total_dur):
    try:
        with wave.open(str(wav_path), "rb") as wf:
            sr = wf.getframerate()
            n_ch = wf.getnchannels()
            raw = wf.readframes(wf.getnframes())
            pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
            if n_ch > 1:
                pcm = pcm.reshape(-1, n_ch).mean(axis=1)
        if len(pcm) == 0:
            return [0.0] * n_frames
        target_samples = int(total_dur * sr)
        if len(pcm) < target_samples:
            pcm = np.pad(pcm, (0, target_samples - len(pcm)))
        chunk = max(1, len(pcm) // n_frames)
        rms = [float(np.sqrt(np.mean(pcm[i*chunk:(i+1)*chunk]**2))) if len(pcm[i*chunk:(i+1)*chunk]) else 0.0 for i in range(n_frames)]
        arr = np.array(rms, dtype=np.float32)
        p95 = float(np.percentile(arr, 95)) + 1e-5
        arr = np.clip(arr / p95, 0.0, 1.0)
        arr = np.convolve(arr, np.array([0.2, 0.6, 0.2], dtype=np.float32), mode="same")
        return [round(float(x), 3) for x in arr]
    except Exception as e:
        print("[LipSync] Fallback:", e)
        return [0.2] * n_frames

amp_env = compute_speech_envelope("build/voiceover.wav", total_frames, duration)

html_url = Path("scenes/newyear_2027_reel.html").resolve().as_uri()
audio_path = "build/final_audio.wav" if Path("build/final_audio.wav").exists() else "build/voiceover.wav"
out_mp4 = "build/AiMS_NewYear_2027_Reel.mp4"

print(f"[Render v8 TV-Story] {total_frames} frames ({duration:.2f}s @ {fps}fps)")

ffmpeg = subprocess.Popen([
    "ffmpeg", "-y",
    "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
    "-i", audio_path,
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "17",
    "-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.2f}",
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
        page.evaluate("([p, t, amp]) => window.setFrame(p, t, amp)", [progress, t_sec, amp])
        jpg_bytes = page.screenshot(type="jpeg", quality=93)
        ffmpeg.stdin.write(jpg_bytes)
    browser.close()

ffmpeg.stdin.close()
ret = ffmpeg.wait()
if ret != 0:
    raise RuntimeError(f"FFmpeg failed with exit code {ret}")
print(f"DONE: {out_mp4}")
