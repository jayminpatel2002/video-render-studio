import math, wave
import numpy as np

SR = 48000
BPM = 128.0
BEAT = 60.0 / BPM
TOTAL_BEATS = 54
DUR = TOTAL_BEATS * BEAT
N = int(round(DUR * SR))

rng = np.random.default_rng(42)
L = np.zeros(N, dtype=np.float64)
R = np.zeros(N, dtype=np.float64)

def add_stereo(start_s, sig_l, sig_r=None):
    if sig_r is None:
        sig_r = sig_l
    i0 = int(round(start_s * SR))
    if i0 >= N:
        return
    ln = min(len(sig_l), N - i0)
    if ln <= 0:
        return
    L[i0:i0+ln] += sig_l[:ln]
    R[i0:i0+ln] += sig_r[:ln]

def mtof(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))

def make_kick(dur=0.28, amp=0.85, punch=1.0):
    t = np.arange(int(dur * SR)) / SR
    f = 44.0 + (115.0 * punch) * np.exp(-t * 36.0)
    phase = 2.0 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * 10.5) * np.minimum(1.0, t / 0.002)
    click = np.exp(-t * 220.0) * rng.normal(0, 0.25, len(t))
    return amp * (np.sin(phase) * env + click * punch)

for b in range(0, 8, 2):
    add_stereo(b * BEAT, make_kick(0.22, 0.32, 0.45))
for b in range(8, 50):
    add_stereo(b * BEAT, make_kick(0.30, 0.82, 1.0))

def make_clap(amp=0.38):
    t = np.arange(int(0.22 * SR)) / SR
    noise = rng.normal(0, 1, len(t))
    hp = np.diff(noise, prepend=0) * 0.7 + noise * 0.3
    burst = (np.exp(-t * 28.0) + 0.6 * np.exp(-np.maximum(0, t - 0.012) * 35.0))
    body = np.sin(2 * np.pi * 195 * t) * np.exp(-t * 32.0) * 0.35
    return amp * (hp * burst * 0.55 + body), amp * (np.roll(hp, 14) * burst * 0.55 + body)

for b in range(9, 50, 2):
    cl, cr = make_clap(0.36)
    add_stereo(b * BEAT, cl, cr)
def make_hat(dur=0.055, amp=0.14):
    t = np.arange(int(dur * SR)) / SR
    n = rng.normal(0, 1, len(t))
    hp = np.diff(np.diff(n, prepend=0), prepend=0)
    return amp * hp * np.exp(-t * (65.0 if dur < 0.08 else 20.0))

for step in range(8 * 4, 50 * 4):
    t0 = step * (BEAT / 4.0)
    is_off = (step % 4 == 2)
    h = make_hat(0.11 if is_off else 0.045, 0.14 if is_off else 0.07)
    pan = 0.62 if step % 2 == 0 else 0.38
    add_stereo(t0, h * pan, h * (1.0 - pan))

chords = [
    (41, [53, 56, 60, 63]),
    (37, [49, 53, 56, 60]),
    (44, [56, 60, 63, 67]),
    (39, [51, 55, 58, 63]),
]

t_all = np.arange(N) / SR
beat_pos = t_all / BEAT
sidechain = 1.0 - 0.58 * np.exp(-((beat_pos % 1.0) * BEAT) * 14.0)
pad_l = np.zeros(N)
pad_r = np.zeros(N)
bass = np.zeros(N)

for bar in range(0, 14):
    root, notes = chords[bar % 4]
    i0 = int(round(bar * 4 * BEAT * SR))
    i1 = min(N, int(round((bar + 1) * 4 * BEAT * SR)))
    if i0 >= N:
        break
    t = np.arange(i1 - i0) / SR
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (t[-1] - t + 1e-4) / 0.08)
    if bar >= 2:
        fb = mtof(root)
        b_sig = (0.75 * np.sin(2*np.pi*fb*t) + 0.25 * np.sin(4*np.pi*fb*t)) * env
        bass[i0:i1] += b_sig * (0.42 if bar < 12 else 0.28)
    amp_pad = 0.065 if bar < 2 else (0.11 if bar < 12 else 0.14)
    for idx, mn in enumerate(notes):
        f0 = mtof(mn)
        s1 = np.sin(2*np.pi*(f0 * 0.997)*t) + 0.3 * np.sin(4*np.pi*f0*t)
        s2 = np.sin(2*np.pi*(f0 * 1.003)*t) + 0.3 * np.sin(4*np.pi*f0*t)
        pad_l[i0:i1] += s1 * env * amp_pad * (0.6 if idx % 2 == 0 else 0.4)
        pad_r[i0:i1] += s2 * env * amp_pad * (0.4 if idx % 2 == 0 else 0.6)

L += (pad_l + bass) * np.where(beat_pos >= 8, sidechain, 1.0)
R += (pad_r + bass) * np.where(beat_pos >= 8, sidechain, 1.0)
arp_patterns = [
    [65, 68, 72, 75, 72, 68, 75, 77],
    [61, 65, 68, 72, 68, 65, 72, 75],
    [68, 72, 75, 79, 75, 72, 79, 80],
    [63, 67, 70, 75, 70, 67, 75, 77],
]
for step in range(8 * 2, 46 * 2):
    bar = (step // 8) % 4
    note = arp_patterns[bar][step % 8]
    t = np.arange(int(0.24 * SR)) / SR
    f = mtof(note)
    pluck = (np.sin(2*np.pi*f*t) + 0.45*np.sin(4*np.pi*f*t)*np.exp(-t*18) + 0.2*np.sin(6*np.pi*f*t)*np.exp(-t*30))
    pluck *= np.exp(-t * 11.0) * np.minimum(1.0, t / 0.003) * 0.14
    pan = 0.28 + 0.44 * ((step % 4) / 3.0)
    add_stereo(step * (BEAT / 2.0), pluck * pan, pluck * (1.0 - pan))

def make_riser(dur):
    t = np.arange(int(dur * SR)) / SR
    p = t / dur
    sweep = np.sin(2 * np.pi * np.cumsum(180 + 1600 * (p ** 2.4)) / SR)
    noise = rng.normal(0, 1, len(t)) * (p ** 2.2) * 0.22
    return (sweep * (p ** 2.0) * 0.24 + noise)

add_stereo(5.5 * BEAT, make_riser(2.5 * BEAT))

def make_whoosh(amp=0.30):
    t = np.arange(int(0.32 * SR)) / SR
    env = np.sin(np.pi * (t / 0.32)) ** 1.6
    n = rng.normal(0, 1, len(t))
    tone = np.sin(2 * np.pi * np.cumsum(900 - 650 * (t / 0.32)) / SR) * 0.18
    return amp * (n * 0.38 + tone) * env

def make_impact(amp=0.65):
    t = np.arange(int(0.65 * SR)) / SR
    sub = np.sin(2 * np.pi * np.cumsum(85 * np.exp(-t * 4.5) + 34) / SR) * np.exp(-t * 4.2)
    return amp * sub

for b in [8, 14, 22, 30, 38, 46]:
    w = make_whoosh(0.28)
    add_stereo(max(0.0, b * BEAT - 0.16), w * 0.9, np.roll(w, 24) * 0.9)
for b in [8, 46]:
    add_stereo(b * BEAT, make_impact(0.62))

fade_n = int(1.2 * SR)
fade = np.linspace(1.0, 0.0, fade_n) ** 1.5
L[-fade_n:] *= fade
R[-fade_n:] *= fade

L = np.tanh(L * 1.15)
R = np.tanh(R * 1.15)
peak = max(np.max(np.abs(L)), np.max(np.abs(R)), 1e-6)
scale = 0.92 / peak
pcm = np.column_stack((L * scale, R * scale))
pcm16 = np.int16(np.clip(pcm, -1.0, 1.0) * 32767)

with wave.open("soundtrack.wav", "wb") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(pcm16.tobytes())

print(f"Generated soundtrack.wav ({DUR:.4f}s @ {BPM} BPM)")
