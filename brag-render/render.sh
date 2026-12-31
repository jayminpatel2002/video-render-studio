#!/bin/bash
set -e
python3 make_audio.py
python3 render_brag.py
ls -lh output.mp4
