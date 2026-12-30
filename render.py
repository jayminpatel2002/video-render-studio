import subprocess

print("1080x1920 HD test video render ho raha hai...")
subprocess.run([
    "ffmpeg", "-y",
    "-f", "lavfi", "-i", "testsrc2=duration=5:size=1080x1920:rate=30",
    "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
    "-c:v", "libx264", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "output.mp4"
], check=True)
print("Render complete: output.mp4")
