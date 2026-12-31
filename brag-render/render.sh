#!/bin/bash
set -e
echo "=== [1/2] Auto-Syncing Voiceover, Timeline & Studio Audio Mix ==="
python3 mix_audio.py
echo "=== [2/2] Rendering 1080x1920 @ 60fps Hybrid 2D + Exact AiMS UI Video ==="
python3 render_brag.py
ls -lh output.mp4
