import json, wave, subprocess
import numpy as np
from pathlib import Path

SR = 44100
VOICE_WAV = Path("build/voiceover.wav")
OUT_SFX_BGM = Path("build/sfx_bgm.wav")
FINAL_WAV = Path("build/final_audio.wav")

meta = json.loads(Path("build/meta.json").read_text(encoding="utf-8"))
dur = max(24.0, float(meta.get("duration", 24.0)) + 2.0)
n_samples = int(dur * SR)
mix = np.zeros(n_samples, dtype=np.float64)

def add_wave(buf, start_sec, arr, gain=1.0):
    i0 = int(start_sec * SR)
    if i0 < 0 or i0 >= len(buf):
        return
    n = min(len(arr), len(buf) - i0)
    buf[i0:i0+n] += arr[:n] * gain

def make_whoosh(length=0.22):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    rng = np.random.default_rng(808)
    noise = rng.normal(0, 1, len(t))
    env = np.sin(np.pi * t / length) ** 1.5
    return np.convolve(noise, np.ones(14) / 14.0, mode="same") * env

def make_ding(f1=1174.66, f2=1760.0, length=0.26):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return (0.65 * np.sin(2 * np.pi * f1 * t) + 0.35 * np.sin(2 * np.pi * f2 * t)) * np.exp(-t * 11.0)

def make_tap(length=0.05):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return np.sin(2 * np.pi * (880.0 * np.exp(-t * 25.0) + 230.0) * t) * np.exp(-t * 82.0)

def make_chime(length=0.95):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 3.0)
    return (
        0.38 * np.sin(2 * np.pi * 523.25 * t) +
        0.34 * np.sin(2 * np.pi * 659.25 * t) +
        0.30 * np.sin(2 * np.pi * 783.99 * t) +
        0.24 * np.sin(2 * np.pi * 1046.5 * t)
    ) * env

# Bright TV-Commercial Groove (C - G - Am - F with soft marimba plucks)
chords = [
    [261.63, 329.63, 392.00],
    [196.00, 246.94, 293.66],
    [220.00, 261.63, 329.63],
    [174.61, 220.00, 261.63],
]
bgm = np.zeros(n_samples, dtype=np.float64)
beat = 0.5
for idx in range(int(dur / (beat * 4)) + 1):
    st = idx * beat * 4
    i0 = int(st * SR)
    i1 = min(n_samples, int((st + beat * 4) * SR))
    if i0 >= n_samples:
        break
    tc = np.linspace(0, (i1 - i0) / SR, i1 - i0, endpoint=False)
    env = np.minimum(1.0, tc / 0.06) * np.minimum(1.0, ((i1 - i0) / SR - tc) / 0.10)
    freqs = chords[idx % len(chords)]
    pad = sum(np.sin(2 * np.pi * f * tc) for f in freqs) / len(freqs)
    pluck_t = tc % beat
    pluck = np.sin(2 * np.pi * (freqs[2] * 2.0) * tc) * np.exp(-pluck_t * 12.0) * 0.25
    kick = np.sin(2 * np.pi * (90.0 * np.exp(-pluck_t * 18.0) + 42.0) * pluck_t) * np.exp(-pluck_t * 16.0) * 0.22
    bgm[i0:i1] += (pad * 0.65 + pluck + kick) * env

fade_in = min(n_samples, int(0.4 * SR))
fade_out = min(n_samples, int(1.0 * SR))
bgm[:fade_in] *= np.linspace(0, 1, fade_in)
bgm[-fade_out:] *= np.linspace(1, 0, fade_out)
mix += bgm * 0.15

whoosh, ding, tap, chime = make_whoosh(), make_ding(), make_tap(), make_chime()
for frac in (0.18, 0.36, 0.54, 0.72, 0.85):
    add_wave(mix, max(0.0, dur * frac - 0.07), whoosh, gain=0.18)

add_wave(mix, 0.12, chime, gain=0.16)
add_wave(mix, dur * 0.20, ding, gain=0.22)
add_wave(mix, dur * 0.26, tap, gain=0.30)
add_wave(mix, dur * 0.31, tap, gain=0.30)
add_wave(mix, dur * 0.43, tap, gain=0.30)
add_wave(mix, dur * 0.48, tap, gain=0.30)
add_wave(mix, dur * 0.62, tap, gain=0.30)
add_wave(mix, dur * 0.86, chime, gain=0.25)

peak = np.max(np.abs(mix)) + 1e-6
if peak > 0.92:
    mix = mix / peak * 0.92
pcm16 = (mix * 32767.0).astype(np.int16)
with wave.open(str(OUT_SFX_BGM), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(pcm16.tobytes())

cmd = [
    "ffmpeg", "-y",
    "-i", str(VOICE_WAV),
    "-i", str(OUT_SFX_BGM),
    "-filter_complex",
    "[0:a]aresample=44100,apad,volume=1.18[v];[1:a]volume=0.90[b];[v][b]amix=inputs=2:duration=shortest:dropout_transition=2,alimiter=limit=0.95[out]",
    "-map", "[out]",
    "-ar", "44100", "-ac", "2",
    str(FINAL_WAV)
]
subprocess.run(cmd, check=True)
print("[AudioMix v8 TV-Story] Ready:", FINAL_WAV)
