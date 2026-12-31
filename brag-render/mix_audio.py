import json
import math
import os
import subprocess
import wave
from pathlib import Path
import numpy as np

SR = 48000
BRAG_DIR = Path(__file__).resolve().parent
REPO_ROOT = BRAG_DIR.parent

# Exact 12 beats matching the user's Hindi/Hinglish AiMS script
# Proportional weights calibrated to natural Hindi speaking cadence + pauses
BEATS_DEF = [
    ("beat_01_hook_stop",     0.105, "Ek minute ruko... saara paisa gaya kaha?"),
    ("beat_02_daily_leaks",   0.100, "Chai cash, UPI, udhaar... Account khali!"),
    ("beat_03_ai_solution",   0.135, "Free AI personal money manager - auto track, analyze, udhaar"),
    ("beat_04_curiosity",     0.050, "Naam jaanna hai? Aakhir tak dekho!"),
    ("beat_05_sms_popup",     0.130, "Exact UI: Home screen SMS/UPI floating popup + 1-tap save"),
    ("beat_06_cash_dash",     0.105, "Exact UI: Live Cash & UPI balance + 2-second cash entry"),
    ("beat_07_borrow_lend",   0.100, "Exact UI: Borrow & Lend ledger + Risk badges + Auto-reminder"),
    ("beat_08_ai_analytics",  0.095, "Exact UI: Financial Health Score + Tips + Spending Graphs"),
    ("beat_09_offline_power", 0.045, "2D Tech Visual: Works 100% without internet"),
    ("beat_10_brand_reveal",  0.055, "Exact Original Icon + AiMS brand reveal"),
    ("beat_11_playstore_cta", 0.042, "Google Play Store free + Link in bio & description"),
    ("beat_12_share_follow",  0.038, "2D Cartoon Outro: Share with friend + Follow"),
]

AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac")
IGNORE_NAMES = {"soundtrack.wav", "mixed_audio.wav", "voice_decoded.wav"}


def find_voiceover():
    # 1. Explicit voiceover.* inside brag-render/
    for ext in AUDIO_EXTS:
        cand = BRAG_DIR / f"voiceover{ext}"
        if cand.exists() and cand.stat().st_size > 1000:
            return cand

    # 2. Any other audio file inside brag-render/
    for p in sorted(BRAG_DIR.iterdir()):
        if p.is_file() and p.suffix.lower() in AUDIO_EXTS and p.name.lower() not in IGNORE_NAMES:
            if p.stat().st_size > 1000:
                return p

    # 3. Search ../reel_assets/ or repo root
    for folder in [REPO_ROOT / "reel_assets", REPO_ROOT]:
        if folder.exists():
            for p in sorted(folder.iterdir()):
                if p.is_file() and p.suffix.lower() in AUDIO_EXTS and p.name.lower() not in IGNORE_NAMES:
                    if p.stat().st_size > 1000:
                        return p
    return None


def decode_voiceover(src_path: Path):
    """Decode any voiceover file to clean 48kHz stereo float64 array using ffmpeg."""
    tmp_wav = BRAG_DIR / "voice_decoded.wav"
    cmd = [
        "ffmpeg", "-y", "-i", str(src_path),
        "-af", "highpass=f=75,acompressor=threshold=-18dB:ratio=3:attack=8:release=120,loudnorm=I=-15:TP=-1.5:LRA=9",
        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
        str(tmp_wav)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        # Fallback without loudnorm if very short
        cmd_fb = ["ffmpeg", "-y", "-i", str(src_path), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmp_wav)]
        subprocess.run(cmd_fb, check=True)

    with wave.open(str(tmp_wav), "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        arr = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
        arr = arr.reshape(-1, 2)
    try:
        tmp_wav.unlink()
    except OSError:
        pass
    return arr[:, 0], arr[:, 1]


def compute_beat_timeline(voice_mono, total_dur):
    """
    Compute 12 beat boundaries.
    If custom_timings.json exists, respect user overrides.
    Otherwise snap proportional script boundaries to nearest natural speech pause in voiceover!
    """
    custom_file = BRAG_DIR / "custom_timings.json"
    if custom_file.exists():
        try:
            data = json.loads(custom_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "beats" in data and len(data["beats"]) == len(BEATS_DEF):
                print("Loaded custom_timings.json overrides.")
                return data
        except Exception as e:
            print(f"Warning: could not parse custom_timings.json ({e}), using auto-sync.")

    # Calculate RMS envelope in 20ms windows for pause detection
    win = int(0.02 * SR)
    has_voice = voice_mono is not None and len(voice_mono) > win * 10
    if has_voice:
        n_wins = len(voice_mono) // win
        rms = np.sqrt(np.mean(voice_mono[:n_wins * win].reshape(n_wins, win) ** 2, axis=1) + 1e-12)
        rms_smooth = np.convolve(rms, np.ones(5) / 5.0, mode="same")
    else:
        rms_smooth = None

    total_w = sum(w for _, w, _ in BEATS_DEF)
    cum = 0.0
    boundaries = [0.0]
    for i in range(len(BEATS_DEF) - 1):
        cum += BEATS_DEF[i][1]
        ideal_t = (cum / total_w) * total_dur
        snapped_t = ideal_t
        if has_voice:
            # Search +/- 0.85s around ideal_t for lowest vocal energy (natural pause)
            search_rad = min(0.85, (BEATS_DEF[i][1] / total_w) * total_dur * 0.28)
            i_lo = max(1, int((ideal_t - search_rad) / 0.02))
            i_hi = min(len(rms_smooth) - 2, int((ideal_t + search_rad) / 0.02))
            if i_hi > i_lo:
                seg = rms_smooth[i_lo:i_hi]
                # Slight preference for staying near ideal_t while strongly favoring quiet pauses
                offsets = np.abs(np.arange(i_lo, i_hi) * 0.02 - ideal_t)
                score = seg + 0.015 * offsets
                best_idx = i_lo + int(np.argmin(score))
                snapped_t = max(boundaries[-1] + 1.2, best_idx * 0.02)
        boundaries.append(round(snapped_t, 3))
    boundaries.append(round(total_dur, 3))

    beats = []
    for i, (bid, _, desc) in enumerate(BEATS_DEF):
        beats.append({
            "index": i,
            "id": bid,
            "start": boundaries[i],
            "end": boundaries[i + 1],
            "desc": desc,
        })

    return {
        "duration": round(total_dur, 3),
        "has_voiceover": bool(has_voice),
        "beats": beats,
    }


def mtof(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synthesize_music_and_sfx(timeline, voice_l=None, voice_r=None):
    dur = float(timeline["duration"])
    N = int(round(dur * SR))
    rng = np.random.default_rng(2026)

    M_L = np.zeros(N, dtype=np.float64)
    M_R = np.zeros(N, dtype=np.float64)
    SFX_L = np.zeros(N, dtype=np.float64)
    SFX_R = np.zeros(N, dtype=np.float64)

    def add_buf(BL, BR, start_s, sl, sr=None):
        if sr is None:
            sr = sl
        i0 = int(round(start_s * SR))
        if i0 < 0:
            sl = sl[-i0:]
            sr = sr[-i0:]
            i0 = 0
        if i0 >= N:
            return
        ln = min(len(sl), N - i0)
        if ln <= 0:
            return
        BL[i0:i0 + ln] += sl[:ln]
        BR[i0:i0 + ln] += sr[:ln]

    BPM = 118.0
    BEAT = 60.0 / BPM
    total_beats = int(math.ceil(dur / BEAT))

    # --- 1. Modern /brag Tech-Fintech Instrumental Bed ---
    def make_soft_kick(amp=0.52):
        t = np.arange(int(0.26 * SR)) / SR
        f = 46.0 + 95.0 * np.exp(-t * 34.0)
        ph = 2.0 * np.pi * np.cumsum(f) / SR
        env = np.exp(-t * 11.0) * np.minimum(1.0, t / 0.003)
        return amp * np.sin(ph) * env

    def make_rim(amp=0.20):
        t = np.arange(int(0.09 * SR)) / SR
        n = rng.normal(0, 1, len(t))
        hp = np.diff(n, prepend=0)
        tone = np.sin(2 * np.pi * 680 * t) * np.exp(-t * 55.0)
        return amp * (hp * np.exp(-t * 48.0) * 0.45 + tone * 0.55)

    def make_hat(dur_s=0.045, amp=0.08):
        t = np.arange(int(dur_s * SR)) / SR
        n = rng.normal(0, 1, len(t))
        hp = np.diff(np.diff(n, prepend=0), prepend=0)
        return amp * hp * np.exp(-t * (65.0 if dur_s < 0.07 else 24.0))

    # Kick & soft groove throughout
    for b in range(total_beats):
        t0 = b * BEAT
        if b >= 4:
            add_buf(M_L, M_R, t0, make_soft_kick(0.50))
            if b % 2 == 1:
                r = make_rim(0.20)
                add_buf(M_L, M_R, t0, r * 0.85, np.roll(r, 12) * 0.85)
        elif b % 2 == 0:
            add_buf(M_L, M_R, t0, make_soft_kick(0.24))

    for step in range(4 * 4, total_beats * 4):
        t0 = step * (BEAT / 4.0)
        is_off = (step % 4 == 2)
        h = make_hat(0.085 if is_off else 0.04, 0.085 if is_off else 0.04)
        pan = 0.60 if step % 2 == 0 else 0.40
        add_buf(M_L, M_R, t0, h * pan, h * (1.0 - pan))

    # Warm Lush Chords (Cm9 -> AbMaj7 -> EbMaj7 -> Bb6)
    chords = [
        (36, [48, 55, 58, 62, 63]),  # Cm9
        (44, [44, 51, 55, 60, 63]),  # AbMaj7
        (39, [51, 55, 58, 62, 67]),  # EbMaj7
        (46, [46, 53, 58, 62, 65]),  # Bb6
    ]
    t_all = np.arange(N) / SR
    sidechain = 1.0 - 0.36 * np.exp(-(((t_all / BEAT) % 1.0) * BEAT) * 14.0)

    pad_l = np.zeros(N)
    pad_r = np.zeros(N)
    bass = np.zeros(N)

    total_bars = int(math.ceil(total_beats / 4.0))
    for bar in range(total_bars):
        root, notes = chords[bar % 4]
        i0 = int(round(bar * 4 * BEAT * SR))
        i1 = min(N, int(round((bar + 1) * 4 * BEAT * SR)))
        if i0 >= N:
            break
        t = np.arange(i1 - i0) / SR
        env = np.minimum(1.0, t / 0.12) * np.minimum(1.0, (t[-1] - t + 1e-4) / 0.12)
        fb = mtof(root)
        bass[i0:i1] += (0.8 * np.sin(2 * np.pi * fb * t) + 0.2 * np.sin(4 * np.pi * fb * t)) * env * 0.26
        for idx, mn in enumerate(notes):
            f0 = mtof(mn)
            s1 = np.sin(2 * np.pi * (f0 * 0.998) * t) + 0.22 * np.sin(4 * np.pi * f0 * t)
            s2 = np.sin(2 * np.pi * (f0 * 1.002) * t) + 0.22 * np.sin(4 * np.pi * f0 * t)
            pad_l[i0:i1] += s1 * env * 0.062 * (0.62 if idx % 2 == 0 else 0.38)
            pad_r[i0:i1] += s2 * env * 0.062 * (0.38 if idx % 2 == 0 else 0.62)

    M_L += (pad_l + bass) * sidechain
    M_R += (pad_r + bass) * sidechain

    # Subtle bright tech marimba/pluck pulse
    arp = [
        [60, 63, 67, 70, 67, 63, 72, 70],
        [60, 63, 68, 72, 68, 63, 75, 72],
        [63, 67, 70, 74, 70, 67, 75, 74],
        [62, 65, 70, 74, 70, 65, 72, 70],
    ]
    for step in range(4 * 2, total_beats * 2):
        bar = (step // 8) % 4
        mn = arp[bar][step % 8]
        t = np.arange(int(0.20 * SR)) / SR
        f = mtof(mn)
        pl = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 22)) * np.exp(-t * 13.0) * 0.075
        pan = 0.32 + 0.36 * ((step % 4) / 3.0)
        add_buf(M_L, M_R, step * (BEAT / 2.0), pl * pan, pl * (1.0 - pan))

    # --- 2. Scene-Synced Foley & UI SFX ---
    def sfx_whoosh(amp=0.22):
        t = np.arange(int(0.28 * SR)) / SR
        env = np.sin(np.pi * (t / 0.28)) ** 1.7
        n = rng.normal(0, 1, len(t))
        tone = np.sin(2 * np.pi * np.cumsum(820 - 580 * (t / 0.28)) / SR) * 0.16
        return amp * (n * 0.28 + tone) * env

    def sfx_ping(f1=880, f2=1318.5, amp=0.28):
        t1 = np.arange(int(0.11 * SR)) / SR
        t2 = np.arange(int(0.22 * SR)) / SR
        s1 = np.sin(2 * np.pi * f1 * t1) * np.exp(-t1 * 22.0)
        s2 = np.sin(2 * np.pi * f2 * t2) * np.exp(-t2 * 14.0)
        out = np.zeros(int(0.32 * SR))
        out[:len(s1)] += s1
        out[int(0.085 * SR):int(0.085 * SR) + len(s2)] += s2
        return amp * out

    def sfx_pop(f=520, amp=0.26):
        t = np.arange(int(0.08 * SR)) / SR
        ph = 2 * np.pi * np.cumsum(f + 340 * np.exp(-t * 60.0)) / SR
        return amp * np.sin(ph) * np.exp(-t * 42.0)

    def sfx_impact(amp=0.52):
        t = np.arange(int(0.75 * SR)) / SR
        sub = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 4.2) + 34) / SR) * np.exp(-t * 3.8)
        shimmer = (np.sin(2 * np.pi * 523.25 * t) + np.sin(2 * np.pi * 659.25 * t) + np.sin(2 * np.pi * 783.99 * t)) * np.exp(-t * 4.5) * 0.11
        return amp * (sub + shimmer)

    beats = timeline["beats"]
    for b in beats:
        st = b["start"]
        en = b["end"]
        bd = en - st
        bid = b["id"]
        if b["index"] > 0:
            w = sfx_whoosh(0.18)
            add_buf(SFX_L, SFX_R, max(0.0, st - 0.12), w * 0.9, np.roll(w, 20) * 0.9)
        if bid == "beat_02_daily_leaks":
            add_buf(SFX_L, SFX_R, st + bd * 0.08, sfx_pop(480, 0.22))
            add_buf(SFX_L, SFX_R, st + bd * 0.34, sfx_pop(620, 0.22))
            add_buf(SFX_L, SFX_R, st + bd * 0.58, sfx_pop(540, 0.22))
        elif bid == "beat_05_sms_popup":
            add_buf(SFX_L, SFX_R, st + bd * 0.24, sfx_ping(987.77, 1318.5, 0.26))
            add_buf(SFX_L, SFX_R, st + bd * 0.66, sfx_pop(640, 0.22))
            add_buf(SFX_L, SFX_R, st + bd * 0.84, sfx_ping(783.99, 1046.5, 0.24))
        elif bid == "beat_06_cash_dash":
            add_buf(SFX_L, SFX_R, st + bd * 0.68, sfx_pop(580, 0.22))
            add_buf(SFX_L, SFX_R, st + bd * 0.85, sfx_ping(880.0, 1174.6, 0.24))
        elif bid == "beat_07_borrow_lend":
            add_buf(SFX_L, SFX_R, st + bd * 0.65, sfx_ping(1046.5, 1396.9, 0.22))
        elif bid == "beat_09_offline_power":
            add_buf(SFX_L, SFX_R, st + bd * 0.28, sfx_pop(420, 0.22))
        elif bid == "beat_10_brand_reveal":
            add_buf(SFX_L, SFX_R, st + 0.05, sfx_impact(0.50))
        elif bid == "beat_11_playstore_cta":
            add_buf(SFX_L, SFX_R, st + bd * 0.48, sfx_ping(783.99, 1174.6, 0.24))

    # --- 3. Smart Voiceover Sidechain Ducking & Mastering ---
    if voice_l is not None and voice_r is not None:
        v_len = min(len(voice_l), N)
        V_L = np.zeros(N, dtype=np.float64)
        V_R = np.zeros(N, dtype=np.float64)
        V_L[:v_len] = voice_l[:v_len]
        V_R[:v_len] = voice_r[:v_len]

        # Build smooth voice activity ducking curve (music at 0.20 during speech, 0.50 in pauses)
        mono = 0.5 * (np.abs(V_L) + np.abs(V_R))
        win = int(0.18 * SR)
        kernel = np.ones(win) / win
        env_v = np.convolve(mono, kernel, mode="same")
        speech_mask = np.clip((env_v - 0.015) / 0.05, 0.0, 1.0)
        music_gain = 0.44 - 0.27 * speech_mask  # ducks cleanly under voice, swells in gaps

        L = V_L * 1.0 + M_L * music_gain + SFX_L * 0.72
        R = V_R * 1.0 + M_R * music_gain + SFX_R * 0.72
    else:
        L = M_L * 0.85 + SFX_L * 0.85
        R = M_R * 0.85 + SFX_R * 0.85

    # Clean outro fade (last 0.9s)
    fade_n = min(int(0.9 * SR), N)
    fade = np.linspace(1.0, 0.0, fade_n) ** 1.4
    L[-fade_n:] *= fade
    R[-fade_n:] *= fade

    # Soft limiter & normalize to -0.8 dBFS
    L = np.tanh(L * 1.05)
    R = np.tanh(R * 1.05)
    peak = max(float(np.max(np.abs(L))), float(np.max(np.abs(R))), 1e-6)
    scale = 0.92 / peak
    pcm = np.column_stack((L * scale, R * scale))
    pcm16 = np.int16(np.clip(pcm, -1.0, 1.0) * 32767)

    out_wav = BRAG_DIR / "mixed_audio.wav"
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())
    return out_wav


def main():
    vo_path = find_voiceover()
    voice_l = voice_r = voice_mono = None

    if vo_path is not None:
        print(f"Found voiceover: {vo_path}")
        voice_l, voice_r = decode_voiceover(vo_path)
        voice_mono = 0.5 * (voice_l + voice_r)
        # Add 0.8s tail for clean outro finish
        total_dur = len(voice_l) / SR + 0.8
    else:
        print("NOTICE: No voiceover file found in brag-render/ or reel_assets/. Using 56.0s instrumental timeline.")
        total_dur = 56.0

    timeline = compute_beat_timeline(voice_mono, total_dur)
    tl_path = BRAG_DIR / "timeline.json"
    tl_path.write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    print(f"Wrote timeline.json ({timeline['duration']:.2f}s, voiceover={timeline['has_voiceover']})")
    for b in timeline["beats"]:
        print(f"  [{b['index']:02d}] {b['id']:22s} {b['start']:6.2f}s -> {b['end']:6.2f}s")

    out_wav = synthesize_music_and_sfx(timeline, voice_l, voice_r)
    print(f"Generated {out_wav.name} ({out_wav.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
