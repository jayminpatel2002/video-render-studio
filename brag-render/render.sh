#!/usr/bin/env bash
set -e

# Navigate to script directory
cd "$(dirname "$0")"

echo "=================================================="
echo " AiMS /brag-slim Launch Video Renderer"
echo " Target: 1080x1920 @ 30fps, 20s (output.mp4)"
echo "=================================================="

# Check Python and dependencies
python3 -c "import PIL, numpy" 2>/dev/null || {
    echo "Error: Python Pillow or NumPy not found."
    exit 1
}

# Run build pipeline
python3 build_video.py

echo "=================================================="
echo " Build Complete!"
echo " Output video: ./output.mp4"
echo " Poster image: ./brag.jpg"
echo " Share copy:   ./share-copy.txt"
echo " Plan:         ./brag-plan.md"
echo "=================================================="
