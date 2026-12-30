#!/usr/bin/env python3
"""
AiMS Pro Reel Pipeline (1080x1920 @ 30fps, ZERO SUBTITLES)
- Syncs automatically to your generated voiceover audio (reel_assets/voiceover.mp3 or .wav)
- Fetches highly relatable portrait stock clips via Pixabay API (with optional Pexels fallback)
- Captures exact 1080x1920 frame-accurate app screens from aims_exact_app_reel.html via Playwright
- Stitches everything with smooth FFmpeg xfade transitions, color grading, and -14 LUFS mastering
"""

import json
import math
import os
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

W, H, FPS = 1080, 1920, 30
WORK = Path("reel_build_work")
ASSETS = Path("reel_assets")
HTML_FILE = Path("aims_exact_app_reel.html").resolve()
OUT_VIDEO = Path("AiMS_Final_Reel_1080x1920.mp4")

PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
PEXELS_KEY = os.environ.get("PEXELS_API_KEY", "").strip()

# Default 7-Beat Relatable Reel Structure (Proportions auto-scale to your exact voiceover duration!)
# Override exact seconds anytime by placing reel_assets/timeline.json
DEFAULT_BEATS = [
    {
        "id": "beat_01_hook_problem",
        "kind": "stock",
        "weight": 0.14,
        "pixabay_queries": [
            "indian man looking smartphone stressed money",
            "person stressed checking phone finance bills",
            "counting money wallet stressed mobile"
        ],
        "pexels_queries": [
            "stressed person checking smartphone bills",
            "person looking at phone worried finance"
        ],
        "transition": "fade"
    },
    {
        "id": "beat_02_upi_payment",
        "kind": "stock",
        "weight": 0.11,
        "pixabay_queries": [
            "smartphone contactless payment cafe shop",
            "mobile qr code payment hand phone",
            "paying with smartphone coffee shop"
        ],
        "pexels_queries": [
            "paying with smartphone cafe vertical",
            "mobile payment qr code shop"
        ],
        "transition": "smoothleft"
    },
    {
        "id": "beat_03_aims_sms_popup",
        "kind": "html",
        "scene": 0,
        "weight": 0.20,
        "transition": "wipeup"
    },
    {
        "id": "beat_04_aims_home_balance",
        "kind": "html",
        "scene": 1,
        "weight": 0.15,
        "transition": "smoothleft"
    },
    {
        "id": "beat_05_aims_borrow_lend",
        "kind": "html",
        "scene": 2,
        "weight": 0.15,
        "transition": "smoothleft"
    },
    {
        "id": "beat_06_aims_analytics_ai",
        "kind": "html",
        "scene": 3,
        "weight": 0.14,
        "transition": "fade"
    },
    {
        "id": "beat_07_aims_outro",
        "kind": "html",
        "scene": 4,
        "weight": 0.11,
        "transition": "fade"
    }
]


def run(cmd):
    print(">>>", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def find_voiceover():
    for ext in ("voiceover.mp3", "voiceover.wav", "voiceover.m4a", "audio.mp3", "audio.wav"):
        p = ASSETS / ext
        if p.exists():
            return p
    # Fallback: pick first audio file inside reel_assets/
    if ASSETS.exists():
        for p in sorted(ASSETS.iterdir()):
            if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".aac", ".ogg"):
                return p
    raise FileNotFoundError(
        "Voiceover audio not found! Put your generated voice at reel_assets/voiceover.mp3 (or .wav)."
    )


def get_audio_duration(audio_path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio_path)
    ], text=True).strip()
    return float(out)


def detect_speech_pauses(audio_path: Path):
    """Detect natural voiceover pauses via ffmpeg silencedetect for cleaner cut snapping."""
    p = subprocess.run([
        "ffmpeg", "-i", str(audio_path),
        "-af", "silencedetect=noise=-32dB:d=0.28",
        "-f", "null", "-"
    ], capture_output=True, text=True)
    pauses = []
    for line in p.stderr.splitlines():
        if "silence_end:" in line:
            try:
                sec = float(line.split("silence_end:")[1].strip().split()[0])
                pauses.append(sec)
            except Exception:
                pass
    return pauses


def http_get_json(url: str, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "AiMS-Reel-Studio/1.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def download_file(url: str, dst: Path):
    req = urllib.request.Request(url, headers={"User-Agent": "AiMS-Reel-Studio/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        shutil.copyfileobj(r, f)


def fetch_stock_video(beat: dict, cache_dir: Path, used_ids: set) -> Path:
    """Fetch most relatable high-res video from Pixabay API (preferring vertical 9:16), with Pexels fallback."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    raw_out = cache_dir / f"{beat['id']}_raw.mp4"
    if raw_out.exists() and raw_out.stat().st_size > 100_000:
        print(f"Using cached stock clip: {raw_out}")
        return raw_out

    # 1. Try Pixabay API
    if PIXABAY_KEY:
        for q in beat.get("pixabay_queries", []):
            url = (
                "https://pixabay.com/api/videos/?"
                + urllib.parse.urlencode({
                    "key": PIXABAY_KEY,
                    "q": q,
                    "video_type": "film",
                    "per_page": 15,
                    "safesearch": "true"
                })
            )
            try:
                data = http_get_json(url)
                hits = data.get("hits", [])
                # Score hits: strongly prefer portrait/vertical, HD width >= 720, duration >= 4s, not already used
                ranked = []
                for h in hits:
                    vid_id = f"pb_{h.get('id')}"
                    if vid_id in used_ids:
                        continue
                    vids = h.get("videos", {})
                    cand = vids.get("large") or vids.get("medium") or vids.get("small")
                    if not cand or not cand.get("url"):
                        continue
                    vw, vh = cand.get("width", 0), cand.get("height", 0)
                    dur = h.get("duration", 0)
                    is_vertical = vh > vw
                    score = (1000 if is_vertical else 0) + (300 if dur >= 4 else 0) + min(vw, 1080)
                    ranked.append((score, vid_id, cand["url"], vw, vh, dur))
                ranked.sort(reverse=True)
                if ranked:
                    _, vid_id, vid_url, vw, vh, dur = ranked[0]
                    print(f"[Pixabay] '{q}' -> {vid_id} ({vw}x{vh}, {dur}s)")
                    download_file(vid_url, raw_out)
                    used_ids.add(vid_id)
                    return raw_out
            except Exception as e:
                print(f"[Pixabay warn] query='{q}': {e}")

    # 2. Optional Pexels API fallback
    if PEXELS_KEY:
        for q in beat.get("pexels_queries", beat.get("pixabay_queries", [])):
            url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode({
                "query": q, "orientation": "portrait", "per_page": 10
            })
            try:
                data = http_get_json(url, headers={"Authorization": PEXELS_KEY, "User-Agent": "AiMS-Reel-Studio/1.0"})
                for v in data.get("videos", []):
                    vid_id = f"px_{v.get('id')}"
                    if vid_id in used_ids:
                        continue
                    files = sorted(
                        [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("height", 0) >= 960],
                        key=lambda x: abs(x.get("width", 0) - 1080)
                    )
                    if files:
                        print(f"[Pexels] '{q}' -> {vid_id}")
                        download_file(files[0]["link"], raw_out)
                        used_ids.add(vid_id)
                        return raw_out
            except Exception as e:
                print(f"[Pexels warn] query='{q}': {e}")

    # 3. Local manual clip fallback if provided in reel_assets/clips/
    local_clip = ASSETS / "clips" / f"{beat['id']}.mp4"
    if local_clip.exists():
        return local_clip

    raise RuntimeError(
        f"No stock video found for {beat['id']}. Set PIXABAY_API_KEY (or PEXELS_API_KEY) secret."
    )


def process_stock_clip(raw_path: Path, dur: float, out_path: Path):
    """Crop/scale cleanly to exact 1080x1920 @ 30fps with subtle premium dark-luxe color grade (NO SUBTITLES)."""
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},fps={FPS},"
        f"eq=contrast=1.06:saturation=1.08:brightness=-0.02,"
        f"vignette=PI/5,setsar=1"
    )
    run([
        "ffmpeg", "-y", "-stream_loop", "-1",
        "-i", raw_path,
        "-t", f"{dur:.3f}",
        "-vf", vf,
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", out_path
    ])


def render_html_scene(scene_idx: int, dur: float, out_path: Path):
    """Frame-exact 1080x1920 @ 30fps capture of aims_exact_app_reel.html via Playwright Chromium."""
    from playwright.sync_api import sync_playwright

    frames_dir = WORK / f"frames_scene_{scene_idx}"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    total_frames = max(1, int(round(dur * FPS)))
    url = f"file://{HTML_FILE}?render=1&scene={scene_idx}"
    print(f"[HTML Render] Scene {scene_idx} -> {total_frames} frames ({dur:.2f}s) @ {W}x{H}")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        page.goto(url, wait_until="networkidle")
        page.wait_for_timeout(300)

        for fidx in range(total_frames):
            prog = fidx / max(1, total_frames - 1)
            page.evaluate(f"window.renderScene({scene_idx}, {prog:.6f})")
            page.screenshot(path=str(frames_dir / f"f_{fidx:05d}.png"), type="png")
        browser.close()

    run([
        "ffmpeg", "-y", "-framerate", str(FPS),
        "-i", str(frames_dir / "f_%05d.png"),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        str(out_path)
    ])
    shutil.rmtree(frames_dir, ignore_errors=True)


def build_timeline(total_dur: float, pauses: list):
    """Load custom reel_assets/timeline.json if present, else auto-sync DEFAULT_BEATS to voiceover duration & pauses."""
    custom = ASSETS / "timeline.json"
    if custom.exists():
        beats = json.loads(custom.read_text(encoding="utf-8"))
        print(f"Loaded custom timeline from {custom} ({len(beats)} beats)")
        return beats

    xfade = 0.35
    # Account for xfade overlaps so total stitched video matches exact voiceover duration
    n = len(DEFAULT_BEATS)
    total_raw_needed = total_dur + xfade * (n - 1)
    beats = []
    acc = 0.0
    for idx, b in enumerate(DEFAULT_BEATS):
        item = dict(b)
        raw_d = total_raw_needed * b["weight"]
        # Snap cut end near a natural speech pause within ±0.45s (except last beat)
        target_end = acc + raw_d - (xfade if idx > 0 else 0.0)
        if idx < n - 1 and pauses:
            nearest = min(pauses, key=lambda t: abs(t - target_end))
            if abs(nearest - target_end) <= 0.45:
                raw_d += (nearest - target_end)
        item["duration"] = max(2.2, round(raw_d, 3))
        acc += item["duration"] - (xfade if idx > 0 else 0.0)
        beats.append(item)

    # Adjust final beat slightly so exact final duration == voiceover duration
    drift = total_dur - acc
    beats[-1]["duration"] = max(2.2, round(beats[-1]["duration"] + drift, 3))
    return beats


def stitch_with_xfade(clip_paths, transitions, xfade_dur, video_only_out: Path):
    cmd = ["ffmpeg", "-y"]
    for cp in clip_paths:
        cmd += ["-i", str(cp)]

    # Measure exact clip durations
    durs = [get_audio_duration(cp) for cp in clip_paths]
    filters = []
    prev_lbl = "[0:v]"
    offset = durs[0] - xfade_dur

    for i in range(1, len(clip_paths)):
        tr = transitions[i] if i < len(transitions) else "fade"
        out_lbl = f"[v{i}]" if i < len(clip_paths) - 1 else "[vout]"
        filters.append(
            f"{prev_lbl}[{i}:v]xfade=transition={tr}:duration={xfade_dur:.3f}:offset={max(0.1, offset):.3f}{out_lbl}"
        )
        prev_lbl = out_lbl
        offset += durs[i] - xfade_dur

    cmd += [
        "-filter_complex", ";".join(filters),
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        str(video_only_out)
    ]
    run(cmd)


def mux_final_audio(video_only: Path, voiceover: Path, total_dur: float, out_final: Path):
    bgm = ASSETS / "bgm.mp3"
    if bgm.exists():
        # Voiceover mastered to -14 LUFS + soft BGM ducked at -22dB underneath (NO SUBTITLES)
        fc = (
            "[1:a]loudnorm=I=-14:TP=-1.5:LRA=9[vo];"
            f"[2:a]aloop=loop=-1:size=2e+09,atrim=0:{total_dur:.3f},volume=0.11,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={max(0.5, total_dur-1.5):.3f}:d=1.5[bg];"
            "[vo][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]"
        )
        run([
            "ffmpeg", "-y",
            "-i", video_only, "-i", voiceover, "-i", bgm,
            "-filter_complex", fc,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest",
            str(out_final)
        ])
    else:
        run([
            "ffmpeg", "-y",
            "-i", video_only, "-i", voiceover,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest",
            str(out_final)
        ])


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    voiceover = find_voiceover()
    total_dur = get_audio_duration(voiceover)
    print(f"Voiceover: {voiceover} | Duration: {total_dur:.2f}s")

    pauses = detect_speech_pauses(voiceover)
    print(f"Detected {len(pauses)} speech pause points: {[round(x, 2) for x in pauses[:12]]}")

    beats = build_timeline(total_dur, pauses)
    print("Final Beat Timeline:")
    for b in beats:
        print(f"  - {b['id']} ({b['kind']}) -> {b['duration']}s")

    used_ids = set()
    rendered_clips = []
    transitions = []
    cache_dir = WORK / "stock_cache"

    for b in beats:
        clip_out = WORK / f"{b['id']}.mp4"
        if b["kind"] == "stock":
            raw = fetch_stock_video(b, cache_dir, used_ids)
            process_stock_clip(raw, b["duration"], clip_out)
        elif b["kind"] == "html":
            render_html_scene(int(b["scene"]), b["duration"], clip_out)
        else:
            raise ValueError(f"Unknown beat kind: {b['kind']}")
        rendered_clips.append(clip_out)
        transitions.append(b.get("transition", "fade"))

    video_only = WORK / "stitched_video_only.mp4"
    stitch_with_xfade(rendered_clips, transitions, 0.35, video_only)
    mux_final_audio(video_only, voiceover, total_dur, OUT_VIDEO)
    print(f"\n>>> DONE! Final 1080x1920 Reel (No Subtitles) saved at: {OUT_VIDEO.resolve()}")


if __name__ == "__main__":
    main()
