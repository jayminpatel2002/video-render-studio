import wave, subprocess
import numpy as np
from pathlib import Path

SR = 44100
VOICE_WAV = Path("build/voiceover.wav")
OUT_SFX_BGM = Path("build/sfx_bgm.wav")
FINAL_WAV = Path("build/final_audio.wav")

with wave.open(str(VOICE_WAV), "rb") as wf:
    voice_dur = wf.getnframes() / float(wf.getframerate())

dur = round(voice_dur + 0.85, 2)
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
    rng = np.random.default_rng(1313)
    noise = rng.normal(0, 1, len(t))
    env = np.sin(np.pi * t / length) ** 1.4
    sweep = np.sin(2 * np.pi * (190 + 780 * (t / length)) * t) * 0.25
    return (np.convolve(noise, np.ones(14) / 14.0, mode="same") * 0.85 + sweep) * env

def make_pop(freq=580.0, length=0.065):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return np.sin(2 * np.pi * (freq * np.exp(-t * 18.0) + 180.0) * t) * np.exp(-t * 55.0)

def make_ding(f1=1046.5, f2=1567.98, length=0.28):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return (0.62 * np.sin(2 * np.pi * f1 * t) + 0.38 * np.sin(2 * np.pi * f2 * t)) * np.exp(-t * 10.5)

def make_tap(length=0.045):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return np.sin(2 * np.pi * (920.0 * np.exp(-t * 25.0) + 230.0) * t) * np.exp(-t * 82.0)

def make_tick(length=0.035):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return np.sin(2 * np.pi * 1650.0 * t) * np.exp(-t * 110.0)

def make_kick(length=0.14):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    f = 125.0 * np.exp(-t * 28.0) + 46.0
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 18.0)

def make_snap(length=0.06):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    rng = np.random.default_rng(99)
    return rng.normal(0, 1, len(t)) * np.exp(-t * 75.0) * 0.45

def make_kalimba(freq, length=0.38):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    return (0.72 * np.sin(2 * np.pi * freq * t) + 0.28 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 22.0)) * np.exp(-t * 9.5)

def make_chime(length=1.05):
    t = np.linspace(0, length, int(SR * length), endpoint=False)
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 2.6)
    return (
        0.36 * np.sin(2 * np.pi * 523.25 * t) +
        0.32 * np.sin(2 * np.pi * 659.25 * t) +
        0.28 * np.sin(2 * np.pi * 783.99 * t) +
        0.24 * np.sin(2 * np.pi * 987.77 * t) +
        0.20 * np.sin(2 * np.pi * 1174.66 * t)
    ) * env

# ------------------------------------------------------------------
# PSYCHOLOGICAL 3-PHASE FINTECH SOUNDTRACK (118 BPM = 0.5085s/beat)
# Phase 1 (0.00 - 0.21): Loss-Aversion Tension (Minor pulse + clock ticks)
# Phase 2 (0.21 - 0.88): Dopamine Fintech Control (Warm Rhodes + Kalimba groove + soft beat)
# Phase 3 (0.88 - 1.00): Aspirational Trust Swell (Rich Maj9 chord + sparkle)
# ------------------------------------------------------------------
bgm = np.zeros(n_samples, dtype=np.float64)
beat = 60.0 / 118.0
kick = make_kick()
snap = make_snap()
tick = make_tick()

t_p1_end = dur * 0.21
t_p2_end = dur * 0.88

# Phase 1: Tension Pulse + Ticking Clock
t_cur = 0.0
step = 0
while t_cur < t_p1_end:
    add_wave(bgm, t_cur, tick, gain=0.14 if step % 2 == 0 else 0.08)
    if step % 2 == 0:
        add_wave(bgm, t_cur, kick, gain=0.22)
    t_cur += beat * 0.5
    step += 1

# Minor tension drone for Phase 1
n_p1 = int(t_p1_end * SR)
tp1 = np.linspace(0, t_p1_end, n_p1, endpoint=False)
drone = (0.55 * np.sin(2 * np.pi * 110.0 * tp1) + 0.45 * np.sin(2 * np.pi * 164.81 * tp1)) * (0.65 + 0.35 * np.sin(2 * np.pi * (1.0 / (beat * 2)) * tp1))
bgm[:n_p1] += drone * 0.14

# Phase 2: Modern Fintech Kalimba + Warm Major-7th Chords + Crisp Beat
chords_p2 = [
    [261.63, 329.63, 392.00, 493.88], # Cmaj7
    [220.00, 261.63, 329.63, 392.00], # Am7
    [174.61, 220.00, 261.63, 329.63], # Fmaj7
    [196.00, 246.94, 293.66, 392.00], # G6
]
bar_len = beat * 4.0
t_bar = t_p1_end
bar_idx = 0
while t_bar < t_p2_end:
    i0 = int(t_bar * SR)
    i1 = min(int(t_p2_end * SR), int((t_bar + bar_len) * SR))
    if i1 > i0:
        tc = np.linspace(0, (i1 - i0) / SR, i1 - i0, endpoint=False)
        env = np.minimum(1.0, tc / 0.08) * np.minimum(1.0, ((i1 - i0) / SR - tc) / 0.12)
        freqs = chords_p2[bar_idx % len(chords_p2)]
        pad = sum(np.sin(2 * np.pi * f * tc) for f in freqs) / len(freqs)
        bgm[i0:i1] += pad * env * 0.16
        # Rhythmic kalimba melody + light beat
        for b in range(4):
            bt = t_bar + b * beat
            if bt >= t_p2_end:
                break
            if b in (0, 2):
                add_wave(bgm, bt, kick, gain=0.22)
            if b in (1, 3):
                add_wave(bgm, bt, snap, gain=0.14)
            note_f = freqs[(b + bar_idx) % len(freqs)] * 2.0
            add_wave(bgm, bt, make_kalimba(note_f), gain=0.15)
            add_wave(bgm, bt + beat * 0.5, make_kalimba(freqs[(b + 2) % len(freqs)] * 2.0, 0.25), gain=0.09)
    t_bar += bar_len
    bar_idx += 1

# Phase 3: Inspiring Swell Finale (Cmaj9)
i_p3 = int(t_p2_end * SR)
if i_p3 < n_samples:
    tp3 = np.linspace(0, (n_samples - i_p3) / SR, n_samples - i_p3, endpoint=False)
    env3 = np.minimum(1.0, tp3 / 0.25) * np.minimum(1.0, ((n_samples - i_p3) / SR - tp3) / 0.75)
    swell = sum(np.sin(2 * np.pi * f * tp3) for f in [261.63, 329.63, 392.00, 493.88, 587.33]) / 5.0
    bgm[i_p3:] += swell * env3 * 0.22

fade_in = min(n_samples, int(0.35 * SR))
fade_out = min(n_samples, int(0.85 * SR))
bgm[:fade_in] *= np.linspace(0, 1, fade_in)
bgm[-fade_out:] *= np.linspace(1, 0, fade_out)
mix += bgm * 0.52

# Synced UI & Scene Transition SFX
whoosh, pop, ding, tap, chime = make_whoosh(), make_pop(), make_ding(), make_tap(), make_chime()
for f in (0.02, 0.05, 0.08, 0.14):
    add_wave(mix, dur * f, pop, gain=0.18)
for frac in (0.11, 0.21, 0.40, 0.51, 0.63, 0.74, 0.81, 0.88):
    add_wave(mix, max(0.0, dur * frac - 0.09), whoosh, gain=0.22)
add_wave(mix, dur * 0.23, ding, gain=0.26)
add_wave(mix, dur * 0.30, tap, gain=0.30)
add_wave(mix, dur * 0.34, tap, gain=0.30)
add_wave(mix, dur * 0.37, tap, gain=0.34)
add_wave(mix, dur * 0.46, tap, gain=0.26)
add_wave(mix, dur * 0.57, tap, gain=0.28)
add_wave(mix, dur * 0.68, tap, gain=0.28)
add_wave(mix, dur * 0.77, ding, gain=0.20)
add_wave(mix, dur * 0.89, chime, gain=0.30)

peak = np.max(np.abs(mix)) + 1e-6
if peak > 0.92:
    mix = mix / peak * 0.92
pcm16 = (mix * 32767.0).astype(np.int16)
with wave.open(str(OUT_SFX_BGM), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(pcm16.tobytes())

# Broadcast Studio Voice Mastering + Dynamic Sidechain-Ducking Balance
cmd = [
    "ffmpeg", "-y",
    "-i", str(VOICE_WAV),
    "-i", str(OUT_SFX_BGM),
    "-filter_complex",
    "[0:a]aresample=44100,highpass=f=80,equalizer=f=260:t=q:w=1.2:g=1.8,equalizer=f=3400:t=q:w=1.4:g=2.5,acompressor=threshold=-18dB:ratio=2.8:attack=8:release=120:makeup=2,apad=pad_dur=0.85[v];"
    "[1:a]volume=0.55[b];"
    "[v][b]amix=inputs=2:duration=shortest:dropout_transition=2,alimiter=limit=0.95[out]",
    "-map", "[out]",
    "-ar", "44100", "-ac", "2",
    "-t", f"{dur:.2f}",
    str(FINAL_WAV)
]
subprocess.run(cmd, check=True)
print(f"[AudioMix v13 Psychology+Broadcast] Voice={voice_dur:.2f}s | Final={dur:.2f}s -> {FINAL_WAV}")
