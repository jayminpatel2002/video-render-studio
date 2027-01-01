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

def make_whoosh(length=0.38):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, len(t))
    # Simple moving-average lowpass sweep feel via envelope + sine sweep
    env = np.sin(np.pi * t / length) ** 1.6
    # Smooth noise
    kernel = np.ones(18) / 18.0
    smooth_n = np.convolve(noise, kernel, mode="same")
    sweep = np.sin(2 * np.pi * (140 + 420 * (t / length)) * t) * 0.35
    return (smooth_n * 0.85 + sweep) * env

def make_ding(f1=880.0, f2=1318.5, length=0.35):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.exp(-t * 9.5)
    sig = 0.65 * np.sin(2 * np.pi * f1 * t) + 0.35 * np.sin(2 * np.pi * f2 * t)
    return sig * env

def make_tap(length=0.07):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.exp(-t * 65.0)
    freq = 680.0 * np.exp(-t * 18.0) + 180.0
    return np.sin(2 * np.pi * freq * t) * env

def make_success_chord(length=0.75):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 3.8)
    chord = (
        0.45 * np.sin(2 * np.pi * 523.25 * t) +
        0.35 * np.sin(2 * np.pi * 659.25 * t) +
        0.30 * np.sin(2 * np.pi * 783.99 * t) +
        0.20 * np.sin(2 * np.pi * 1046.5 * t)
    )
    return chord * env

# 1. Warm subtle modern electronic BGM bed (soft chords + gentle pulse)
t_all = np.linspace(0, dur, n_samples, endpoint=False)
# 4-chord progression (Am - F - C - G) cycling every 8 seconds
chords = [
    [220.0, 261.63, 329.63],
    [174.61, 220.0, 261.63],
    [261.63, 329.63, 392.00],
    [196.00, 246.94, 293.66],
]
bgm = np.zeros(n_samples, dtype=np.float64)
chord_len = 2.0
for idx in range(int(dur / chord_len) + 1):
    st = idx * chord_len
    i0 = int(st * SR)
    i1 = min(n_samples, int((st + chord_len) * SR))
    if i0 >= n_samples:
        break
    tc = np.linspace(0, (i1 - i0) / SR, i1 - i0, endpoint=False)
    env = np.minimum(1.0, tc / 0.12) * np.minimum(1.0, ((i1 - i0) / SR - tc) / 0.18)
    freqs = chords[idx % len(chords)]
    pad = sum(np.sin(2 * np.pi * f * tc) for f in freqs) / len(freqs)
    sub = 0.45 * np.sin(2 * np.pi * (freqs[0] * 0.5) * tc)
    # Soft sidechain-style rhythmic pulse at 120 BPM (0.5s)
    pulse = 0.72 + 0.28 * np.sin(2 * np.pi * 2.0 * tc - np.pi / 2)
    bgm[i0:i1] += (pad * 0.7 + sub * 0.3) * env * pulse

# Soft fade in/out on BGM
fade_in = min(n_samples, int(0.8 * SR))
fade_out = min(n_samples, int(1.2 * SR))
bgm[:fade_in] *= np.linspace(0, 1, fade_in)
bgm[-fade_out:] *= np.linspace(1, 0, fade_out)
mix += bgm * 0.11

# 2. Exact Synced SFX Triggers matching scenes/newyear_2027_reel.html
whoosh = make_whoosh()
ding = make_ding()
tap = make_tap()
chord = make_success_chord()

# Scene transitions: 0.22, 0.48, 0.66, 0.85
for frac in (0.22, 0.48, 0.66, 0.85):
    add_wave(mix, max(0.0, dur * frac - 0.12), whoosh, gain=0.22)

# Scene 0 opening sparkle chime
add_wave(mix, 0.15, chord, gain=0.16)

# Scene 2 (0.48 -> 0.66): SMS notification ding + Food tap + Save tap
s2_start, s2_dur = dur * 0.48, dur * 0.18
add_wave(mix, s2_start + s2_dur * 0.14, ding, gain=0.24)
add_wave(mix, s2_start + s2_dur * 0.56, tap, gain=0.35)
add_wave(mix, s2_start + s2_dur * 0.78, tap, gain=0.35)
add_wave(mix, s2_start + s2_dur * 0.80, make_ding(1046.5, 1568.0, 0.28), gain=0.18)

# Scene 4 (0.85 -> 1.0): Big AiMS reveal chord
add_wave(mix, dur * 0.86, chord, gain=0.22)

# Normalize safely and write SFX+BGM wav
peak = np.max(np.abs(mix)) + 1e-6
if peak > 0.92:
    mix = mix / peak * 0.92
pcm16 = (mix * 32767.0).astype(np.int16)
with wave.open(str(OUT_SFX_BGM), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(pcm16.tobytes())

# Mix voiceover (loud & crisp) + sfx_bgm (subtle bed) using FFmpeg
cmd = [
    "ffmpeg", "-y",
    "-i", str(VOICE_WAV),
    "-i", str(OUT_SFX_BGM),
    "-filter_complex",
    "[0:a]aresample=44100,volume=1.15[v];[1:a]volume=0.85[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[out]",
    "-map", "[out]",
    "-ar", "44100", "-ac", "2",
    str(FINAL_WAV)
]
subprocess.run(cmd, check=True)
print(f"[AudioMix] Ready: {FINAL_WAV}")
