import json, wave, subprocess
import numpy as np
from pathlib import Path

SR = 44100
VOICE_WAV = Path("build/voiceover.wav")
OUT_SFX_BGM = Path("build/sfx_bgm.wav")
FINAL_WAV = Path("build/final_audio.wav")

meta = json.loads(Path("build/meta.json").read_text(encoding="utf-8"))
dur = max(5.0, float(meta.get("duration", 30.0)))
n_samples = int(dur * SR)
mix = np.zeros(n_samples, dtype=np.float64)

def add_wave(buf, start_sec, arr, gain=1.0):
    i0 = int(start_sec * SR)
    if i0 < 0 or i0 >= len(buf):
        return
    n = min(len(arr), len(buf) - i0)
    buf[i0:i0+n] += arr[:n] * gain

def make_whoosh(length=0.26):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    rng = np.random.default_rng(101)
    noise = rng.normal(0, 1, len(t))
    env = np.sin(np.pi * t / length) ** 1.4
    smooth = np.convolve(noise, np.ones(14) / 14.0, mode="same")
    sweep = np.sin(2 * np.pi * (200 + 620 * (t / length)) * t) * 0.32
    return (smooth * 0.85 + sweep) * env

def make_impact(length=0.45):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    freq = 120.0 * np.exp(-t * 9.0) + 38.0
    env = np.exp(-t * 6.5)
    return np.sin(2 * np.pi * freq * t) * env

def make_ding(f1=987.77, f2=1479.98, length=0.30):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.exp(-t * 11.0)
    return (0.65 * np.sin(2 * np.pi * f1 * t) + 0.35 * np.sin(2 * np.pi * f2 * t)) * env

def make_tap(length=0.055):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.exp(-t * 78.0)
    freq = 820.0 * np.exp(-t * 22.0) + 220.0
    return np.sin(2 * np.pi * freq * t) * env

def make_chord(length=0.75):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.minimum(1.0, t / 0.018) * np.exp(-t * 3.5)
    return (
        0.42 * np.sin(2 * np.pi * 523.25 * t) +
        0.34 * np.sin(2 * np.pi * 659.25 * t) +
        0.30 * np.sin(2 * np.pi * 783.99 * t) +
        0.22 * np.sin(2 * np.pi * 1046.5 * t)
    ) * env

# Sleek Apple/CRED-style rhythmic electronic BGM bed
chords = [
    [220.00, 261.63, 329.63],
    [196.00, 246.94, 293.66],
    [174.61, 220.00, 261.63],
    [164.81, 196.00, 246.94],
]
bgm = np.zeros(n_samples, dtype=np.float64)
chord_len = 1.6
for idx in range(int(dur / chord_len) + 1):
    st = idx * chord_len
    i0 = int(st * SR)
    i1 = min(n_samples, int((st + chord_len) * SR))
    if i0 >= n_samples:
        break
    tc = np.linspace(0, (i1 - i0) / SR, i1 - i0, endpoint=False)
    env = np.minimum(1.0, tc / 0.07) * np.minimum(1.0, ((i1 - i0) / SR - tc) / 0.12)
    freqs = chords[idx % len(chords)]
    pad = sum(np.sin(2 * np.pi * f * tc) for f in freqs) / len(freqs)
    sub = 0.45 * np.sin(2 * np.pi * (freqs[0] * 0.5) * tc)
    pulse = 0.68 + 0.32 * np.sin(2 * np.pi * 2.5 * tc - np.pi / 2)
    bgm[i0:i1] += (pad * 0.70 + sub * 0.30) * env * pulse

fade_in = min(n_samples, int(0.5 * SR))
fade_out = min(n_samples, int(0.9 * SR))
bgm[:fade_in] *= np.linspace(0, 1, fade_in)
bgm[-fade_out:] *= np.linspace(1, 0, fade_out)
mix += bgm * 0.10

whoosh = make_whoosh()
impact = make_impact()
ding = make_ding()
tap = make_tap()
chord = make_chord()

# 7 Cinema Scene Transitions: 0.14, 0.30, 0.46, 0.61, 0.76, 0.88
add_wave(mix, 0.08, impact, gain=0.26)
for frac in (0.14, 0.30, 0.46, 0.61, 0.76, 0.88):
    add_wave(mix, max(0.0, dur * frac - 0.08), whoosh, gain=0.22)
    add_wave(mix, dur * frac, impact, gain=0.14)

# Scene 1 (0.14 -> 0.30): SMS ding + Food tap + Save tap
add_wave(mix, dur * 0.16, ding, gain=0.24)
add_wave(mix, dur * 0.22, tap, gain=0.34)
add_wave(mix, dur * 0.26, tap, gain=0.34)
# Scene 2 (0.30 -> 0.46): +200 tap + Save Expense tap
add_wave(mix, dur * 0.36, tap, gain=0.34)
add_wave(mix, dur * 0.41, tap, gain=0.34)
# Scene 3 (0.46 -> 0.61): Switch to I Lent tab
add_wave(mix, dur * 0.53, tap, gain=0.34)
# Scene 6 (0.88 -> 1.00): Install tap + Finale chord
add_wave(mix, dur * 0.89, chord, gain=0.24)
add_wave(mix, dur * 0.94, tap, gain=0.34)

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
print("[AudioMix v5] Ready:", FINAL_WAV)
