import asyncio, json, pathlib, subprocess
import edge_tts

HERE = pathlib.Path(__file__).parent
TEXT = (HERE / "narration.txt").read_text(encoding="utf8").strip()
VOICE = "en-US-ChristopherNeural"
OUT_MP3 = HERE / "voice.mp3"
OUT_WORDS = HERE / "voice_words.json"

async def main():
    communicate = edge_tts.Communicate(TEXT, VOICE, rate="+4%", pitch="-2Hz", boundary="WordBoundary")
    words = []
    with open(OUT_MP3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "text": chunk["text"],
                    "start": round(chunk["offset"] / 1e7, 3),
                    "end": round((chunk["offset"] + chunk["duration"]) / 1e7, 3),
                })
    OUT_WORDS.write_text(json.dumps(words, indent=2), encoding="utf8")
    dur = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(OUT_MP3)],
        text=True,
    ).strip()
    print(f"VOICE: {VOICE} | DURATION: {float(dur):.2f}s | WORDS: {len(words)}")
    # Print paragraph/sentence checkpoints
    for w in words:
        if any(p in w["text"].lower() for p in ("just", "soviet", "second", "third", "fourth", "fifth", "duty", "protocol", "petrov", "yet", "american", "picked", "dark", "minutes", "investigators", "saved", "reward", "fifteen", "gut")):
            print(f"  {w['start']:6.2f}s  {w['text']}")

asyncio.run(main())
