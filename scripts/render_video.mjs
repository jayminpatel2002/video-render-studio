import fs from 'fs';
import path from 'path';
import { spawn } from 'child_process';
import { chromium } from 'playwright';

const meta = JSON.parse(fs.readFileSync('build/meta.json', 'utf8'));
const duration = Math.max(5, Number(meta.duration) || 30);
const fps = 30;
const totalFrames = Math.ceil(duration * fps);
const htmlUrl = 'file://' + path.resolve('scenes/newyear_2027_reel.html');

console.log(`Rendering ${totalFrames} frames (${duration}s @ ${fps}fps) synced with voiceover.wav...`);

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
await page.goto(htmlUrl, { waitUntil: 'networkidle' });

const ffmpeg = spawn('ffmpeg', [
  '-y',
  '-f', 'image2pipe', '-vcodec', 'png', '-r', String(fps), '-i', '-',
  '-i', 'build/voiceover.wav',
  '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'fast', '-crf', '18',
  '-c:a', 'aac', '-b:a', '192k', '-shortest',
  'build/AiMS_NewYear_2027_Reel.mp4'
], { stdio: ['pipe', 'inherit', 'inherit'] });

for (let i = 0; i < totalFrames; i++) {
  const p = i / Math.max(1, totalFrames - 1);
  await page.evaluate((val) => window.setProgress(val), p);
  const buf = await page.screenshot({ type: 'png' });
  if (!ffmpeg.stdin.write(buf)) {
    await new Promise((r) => ffmpeg.stdin.once('drain', r));
  }
}
ffmpeg.stdin.end();
await new Promise((res, rej) => ffmpeg.on('close', (c) => c === 0 ? res() : rej(new Error('FFmpeg exit ' + c))));
await browser.close();
console.log('DONE: build/AiMS_NewYear_2027_Reel.mp4');
