import json, wave, subprocess
import numpy as np
from pathlib import Path

SR = 44100
VOICE_WAV = Path("build/voiceover.wav")
OUT_SFX_BGM = Path("build/sfx_bgm.wav")
FINAL_WAV = Path("build/final_audio.wav")

meta = json.loads(Path("build/meta.json").read_text(encoding="utf-8"))
dur = max(5.0, float(meta.get("duration", 34.0)))
n_samples = int(dur * SR)
mix = np.zeros(n_samples, dtype=np.float64)

def add_wave(buf, start_sec, arr, gain=1.0):
    i0 = int(start_sec * SR)
    if i0 < 0 or i0 >= len(buf):
        return
    n = min(len(arr), len(buf) - i0)
    buf[i0:i0+n] += arr[:n] * gain

def make_whoosh(length=0.28):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    rng = np.random.default_rng(77)
    noise = rng.normal(0, 1, len(t))
    env = np.sin(np.pi * t / length) ** 1.5
    smooth_n = np.convolve(noise, np.ones(16) / 16.0, mode="same")
    sweep = np.sin(2 * np.pi * (180 + 520 * (t / length)) * t) * 0.3
    return (smooth_n * 0.85 + sweep) * env

def make_ding(f1=920.0, f2=1380.0, length=0.30):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.exp(-t * 10.5)
    return (0.65 * np.sin(2 * np.pi * f1 * t) + 0.35 * np.sin(2 * np.pi * f2 * t)) * env

def make_tap(length=0.06):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.exp(-t * 72.0)
    freq = 760.0 * np.exp(-t * 20.0) + 210.0
    return np.sin(2 * np.pi * freq * t) * env

def make_chord(length=0.70):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 3.8)
    return (
        0.42 * np.sin(2 * np.pi * 523.25 * t) +
        0.34 * np.sin(2 * np.pi * 659.25 * t) +
        0.30 * np.sin(2 * np.pi * 783.99 * t) +
        0.22 * np.sin(2 * np.pi * 1046.5 * t)
    ) * env

# Upbeat modern fintech pulse BGM (clean & light so voiceover shines)
chords = [
    [261.63, 329.63, 392.00],  # C
    [220.00, 261.63, 329.63],  # Am
    [174.61, 220.00, 261.63],  # F
    [196.00, 246.94, 293.66],  # G
]
bgm = np.zeros(n_samples, dtype=np.float64)
chord_len = 1.8
for idx in range(int(dur / chord_len) + 1):
    st = idx * chord_len
    i0 = int(st * SR)
    i1 = min(n_samples, int((st + chord_len) * SR))
    if i0 >= n_samples:
        break
    tc = np.linspace(0, (i1 - i0) / SR, i1 - i0, endpoint=False)
    env = np.minimum(1.0, tc / 0.08) * np.minimum(1.0, ((i1 - i0) / SR - tc) / 0.14)
    freqs = chords[idx % len(chords)]
    pad = sum(np.sin(2 * np.pi * f * tc) for f in freqs) / len(freqs)
    sub = 0.4 * np.sin(2 * np.pi * (freqs[0] * 0.5) * tc)
    pulse = 0.70 + 0.30 * np.sin(2 * np.pi * 2.2 * tc - np.pi / 2)
    bgm[i0:i1] += (pad * 0.72 + sub * 0.28) * env * pulse

fade_in = min(n_samples, int(0.6 * SR))
fade_out = min(n_samples, int(1.0 * SR))
bgm[:fade_in] *= np.linspace(0, 1, fade_in)
bgm[-fade_out:] *= np.linspace(1, 0, fade_out)
mix += bgm * 0.10

whoosh = make_whoosh()
ding = make_ding()
tap = make_tap()
chord = make_chord()

# 8-Scene transitions: 0.13, 0.26, 0.40, 0.53, 0.66, 0.79, 0.89
for frac in (0.13, 0.26, 0.40, 0.53, 0.66, 0.79, 0.89):
    add_wave(mix, max(0.0, dur * frac - 0.08), whoosh, gain=0.20)

add_wave(mix, 0.10, chord, gain=0.16)
# Scene 1 (0.13->0.26): SMS ding + Food tap + Save tap
add_wave(mix, dur * 0.145, ding, gain=0.22)
add_wave(mix, dur * 0.195, tap, gain=0.32)
add_wave(mix, dur * 0.230, tap, gain=0.32)
# Scene 2 (0.26->0.40): +200 tap + Save Expense tap
add_wave(mix, dur * 0.315, tap, gain=0.32)
add_wave(mix, dur * 0.365, tap, gain=0.32)
# Scene 3 (0.40->0.53): Switch to I Lent tab
add_wave(mix, dur * 0.460, tap, gain=0.32)
# Scene 7 (0.89->1.00): Install tap + Finale chord
add_wave(mix, dur * 0.900, chord, gain=0.22)
add_wave(mix, dur * 0.955, tap, gain=0.32)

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
    "[0:a]aresample=44100,volume=1.18[v];[1:a]volume=0.85[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[out]",
    "-map", "[out]",
    "-ar", "44100", "-ac", "2",
    str(FINAL_WAV)
]
subprocess.run(cmd, check=True)
print("[AudioMix] Ready:", FINAL_WAV)
