import wave, subprocess
import numpy as np
from pathlib import Path
from playwright.sync_api import sync_playwright

VOICE_WAV = Path("build/voiceover.wav")
FINAL_WAV = Path("build/final_audio.wav")
AUDIO_PATH = FINAL_WAV if FINAL_WAV.exists() else VOICE_WAV

def get_wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())

voice_dur = get_wav_duration(VOICE_WAV) if VOICE_WAV.exists() else 70.0
duration = round(voice_dur + 0.80, 2)
fps = 60
total_frames = int(duration * fps)

def compute_speech_envelope(wav_path: Path, n_frames: int, total_dur: float):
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
        else:
            pcm = pcm[:target_samples]
        chunk = max(1, len(pcm) // n_frames)
        rms = [
            float(np.sqrt(np.mean(pcm[i * chunk:(i + 1) * chunk] ** 2)))
            if len(pcm[i * chunk:(i + 1) * chunk]) else 0.0
            for i in range(n_frames)
        ]
        arr = np.array(rms, dtype=np.float32)
        p95 = float(np.percentile(arr, 95)) + 1e-5
        arr = np.clip(arr / p95, 0.0, 1.0)
        arr = np.convolve(arr, np.array([0.2, 0.6, 0.2], dtype=np.float32), mode="same")
        return [round(float(x), 3) for x in arr]
    except Exception as e:
        print("[LipSync] Fallback:", e)
        return [0.2] * n_frames

amp_env = compute_speech_envelope(VOICE_WAV, total_frames, duration)

html_url = Path("scenes/newyear_2027_reel.html").resolve().as_uri()
out_mp4 = "build/AiMS_3D_HDR_Guide.mp4"

print(f"[Render v11 3D HDR] Voice={voice_dur:.2f}s | Video={duration:.2f}s | {total_frames} frames @ {fps}fps")

# High-bitrate crisp HDR-graded H.264 encode (CRF 16, bt709 color tags, vivid contrast)
ffmpeg = subprocess.Popen([
    "ffmpeg", "-y",
    "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
    "-i", str(AUDIO_PATH),
    "-vf", "eq=contrast=1.04:saturation=1.10:brightness=0.01",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "16",
    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    "-c:a", "aac", "-b:a", "256k", "-shortest",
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
        jpg_bytes = page.screenshot(type="jpeg", quality=94)
        ffmpeg.stdin.write(jpg_bytes)
    browser.close()

ffmpeg.stdin.close()
ret = ffmpeg.wait()
if ret != 0:
    raise RuntimeError(f"FFmpeg failed with exit code {ret}")
print(f"DONE: {out_mp4}")
