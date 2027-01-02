import wave, subprocess
import numpy as np
from pathlib import Path

SR = 44100
VOICE_WAV = Path("build/voiceover.wav")
OUT_SFX_BGM = Path("build/sfx_bgm.wav")
FINAL_WAV = Path("build/final_audio.wav")

with wave.open(str(VOICE_WAV), "rb") as wf:
    voice_dur = wf.getnframes() / float(wf.getframerate())

dur = round(voice_dur + 0.80, 2)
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
    rng = np.random.default_rng(1111)
    noise = rng.normal(0, 1, len(t))
    env = np.sin(np.pi * t / length) ** 1.4
    sweep = np.sin(2 * np.pi * (180 + 720 * (t / length)) * t) * 0.25
    return (np.convolve(noise, np.ones(14) / 14.0, mode="same") * 0.85 + sweep) * env

def make_pop(freq=560.0, length=0.07):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return np.sin(2 * np.pi * (freq * np.exp(-t * 18.0) + 180.0) * t) * np.exp(-t * 55.0)

def make_ding(f1=1046.5, f2=1567.98, length=0.30):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return (0.62 * np.sin(2 * np.pi * f1 * t) + 0.38 * np.sin(2 * np.pi * f2 * t)) * np.exp(-t * 10.0)

def make_tap(length=0.05):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return np.sin(2 * np.pi * (880.0 * np.exp(-t * 24.0) + 220.0) * t) * np.exp(-t * 80.0)

def make_chime(length=0.95):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 2.8)
    return (
        0.38 * np.sin(2 * np.pi * 523.25 * t) +
        0.34 * np.sin(2 * np.pi * 659.25 * t) +
        0.30 * np.sin(2 * np.pi * 783.99 * t) +
        0.24 * np.sin(2 * np.pi * 1046.5 * t)
    ) * env

# Fresh Deep Cinema Synth-Pulse Bed (completely different from previous chords)
chords = [
    [146.83, 220.00, 293.66, 349.23],  # Dm7
    [130.81, 196.00, 261.63, 329.63],  # Cmaj7
    [116.54, 174.61, 233.08, 293.66],  # Bbmaj7
    [130.81, 196.00, 261.63, 329.63],  # Cmaj7
]
bgm = np.zeros(n_samples, dtype=np.float64)
bar_len = 2.4
for idx in range(int(dur / bar_len) + 1):
    st = idx * bar_len
    i0 = int(st * SR)
    i1 = min(n_samples, int((st + bar_len) * SR))
    if i0 >= n_samples:
        break
    tc = np.linspace(0, (i1 - i0) / SR, i1 - i0, endpoint=False)
    env = np.minimum(1.0, tc / 0.09) * np.minimum(1.0, ((i1 - i0) / SR - tc) / 0.14)
    freqs = chords[idx % len(chords)]
    pad = sum(np.sin(2 * np.pi * f * tc) for f in freqs) / len(freqs)
    arp_t = tc % 0.3
    arp = np.sin(2 * np.pi * (freqs[3] * 2.0) * tc) * np.exp(-arp_t * 14.0) * 0.18
    bgm[i0:i1] += (pad * 0.76 + arp) * env

fade_in = min(n_samples, int(0.4 * SR))
fade_out = min(n_samples, int(0.8 * SR))
bgm[:fade_in] *= np.linspace(0, 1, fade_in)
bgm[-fade_out:] *= np.linspace(1, 0, fade_out)
mix += bgm * 0.11

whoosh, pop, ding, tap, chime = make_whoosh(), make_pop(), make_ding(), make_tap(), make_chime()

for f in (0.02, 0.06, 0.10, 0.14, 0.20):
    add_wave(mix, dur * f, pop, gain=0.18)
for frac in (0.29, 0.62, 0.79, 0.89):
    add_wave(mix, max(0.0, dur * frac - 0.10), whoosh, gain=0.24)
add_wave(mix, dur * 0.32, ding, gain=0.26)
add_wave(mix, dur * 0.42, tap, gain=0.32)
add_wave(mix, dur * 0.51, tap, gain=0.32)
add_wave(mix, dur * 0.58, tap, gain=0.34)
add_wave(mix, dur * 0.70, tap, gain=0.30)
add_wave(mix, dur * 0.81, ding, gain=0.20)
add_wave(mix, dur * 0.90, chime, gain=0.28)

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
    "[0:a]aresample=44100,highpass=f=80,equalizer=f=280:t=q:w=1.2:g=1.8,equalizer=f=3400:t=q:w=1.4:g=2.4,acompressor=threshold=-18dB:ratio=2.8:attack=8:release=120:makeup=2,apad=pad_dur=0.80[v];"
    "[1:a]volume=0.80[b];"
    "[v][b]amix=inputs=2:duration=shortest:dropout_transition=2,alimiter=limit=0.95[out]",
    "-map", "[out]",
    "-ar", "44100", "-ac", "2",
    "-t", f"{dur:.2f}",
    str(FINAL_WAV)
]
subprocess.run(cmd, check=True)
print(f"[AudioMix v11 Broadcast] Voice={voice_dur:.2f}s | Final={dur:.2f}s -> {FINAL_WAV}")
