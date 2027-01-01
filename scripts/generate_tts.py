import os, sys, json, base64, wave, urllib.request, urllib.error
from pathlib import Path

MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
VOICE = os.environ.get("GEMINI_TTS_VOICE", "Fenrir")
RAW_KEYS = os.environ.get("GEMINI_API_KEYS", "")
KEYS = [k.strip() for k in RAW_KEYS.replace(",", "\n").splitlines() if k.strip()]

SCRIPT_TEXT = Path("scripts/script_2027.txt").read_text(encoding="utf-8").strip()
OUT_WAV = Path("build/voiceover.wav")
OUT_META = Path("build/meta.json")
OUT_WAV.parent.mkdir(parents=True, exist_ok=True)

if not KEYS:
    print("ERROR: GEMINI_API_KEYS secret empty hai!")
    sys.exit(1)

def call_tts(api_key):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": SCRIPT_TEXT}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}
            }
        }
    }
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    for p in res["candidates"][0]["content"]["parts"]:
        if "inlineData" in p:
            return base64.b64decode(p["inlineData"]["data"])
    raise RuntimeError("No audio returned in response")

for idx, key in enumerate(KEYS, 1):
    print(f"Trying API Key #{idx}/{len(KEYS)} (Model: {MODEL}, Voice: {VOICE})...")
    try:
        pcm = call_tts(key)
        with wave.open(str(OUT_WAV), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(pcm)
        dur = round(len(pcm) / (24000 * 2), 2)
        OUT_META.write_text(json.dumps({"duration": dur}, indent=2))
        print(f"SUCCESS on Key #{idx}! Audio duration: {dur}s")
        sys.exit(0)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        print(f"Key #{idx} HTTP {e.code}: {body[:300]}")
    except Exception as e:
        print(f"Key #{idx} Error: {e}")

print("FAILED: All GEMINI_API_KEYS exhausted or invalid.")
sys.exit(1)
