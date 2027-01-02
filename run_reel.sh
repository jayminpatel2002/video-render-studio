#!/data/data/com.termux/files/usr/bin/bash
set -e

VOICE="${1:-Fenrir}"
OUT_DIR="/sdcard/Download"

echo "1/4 Pushing v11 (3D HDR 1-Min+ Guide) to GitHub..."
git add scripts/ scenes/ .github/workflows/render-newyear-2027.yml run_reel.sh
if ! git diff --cached --quiet; then
  git commit -m "v11: 3D HDR 60fps 1-min+ guide with realistic Android home screen, exact AiMS popup & rich multi-person history"
  git push
else
  echo "Triggering workflow directly..."
  gh workflow run render-newyear-2027.yml -f voice="$VOICE"
fi

echo "2/4 Waiting 6s for GitHub Actions run to start..."
sleep 6

RUN_ID=$(gh run list --workflow=render-newyear-2027.yml --limit 1 --json databaseId --jq '.[0].databaseId')
echo "3/4 Watching live cloud render (Run ID: $RUN_ID)..."
gh run watch "$RUN_ID" --exit-status

echo "4/4 Downloading final MP4 directly to $OUT_DIR..."
rm -rf /tmp/aims_dl && mkdir -p /tmp/aims_dl
gh run download "$RUN_ID" -n AiMS_3D_HDR_Guide -D /tmp/aims_dl
cp /tmp/aims_dl/AiMS_3D_HDR_Guide.mp4 "$OUT_DIR/AiMS_3D_HDR_Guide.mp4"
rm -rf /tmp/aims_dl

echo "DONE! Video saved at: $OUT_DIR/AiMS_3D_HDR_Guide.mp4"
