"""assemble_video.py: builds captions, ambient bunker soundscape, and muxes the rendered PNG frames into a 9:16 MP4.

Usage:
  python3 assemble_video.py <frames_dir> <out_mp4> <width> <height> <video_fps>
"""
import json, math, os, struct, subprocess, sys, wave

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = sys.argv[1]
OUT_MP4 = sys.argv[2]
W = int(sys.argv[3])
H = int(sys.argv[4])
VFPs = float(sys.argv[5])

SPEC = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf8"))
WORDS = json.load(open(os.path.join(HERE, "voice_words.json"), encoding="utf8"))
DUR = float(SPEC["duration_s"])
VOICE_MP3 = os.path.join(HERE, "voice.mp3")

def fmt_ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def build_ass(path):
    """Build crisp Instagram-safe-zone ASS subtitles (3-4 word documentary chunks + subtle top-left chapter stamps)."""
    font_main = max(24, round(W * 0.068))
    font_stamp = max(18, round(W * 0.042))
    margin_v = round(H * 0.16)
    header = f"""[Script Info]
Title: Stanislav Petrov 1983
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,{font_main},&H00FFFFFF,&H0046D6FF,&H00000000,&H99000000,-1,0,0,0,100,100,0.5,0,1,3.5,1.5,2,42,42,{margin_v},1
Style: Stamp,DejaVu Sans,{font_stamp},&H0046D6FF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,2.5,0,1,2.2,1.0,7,36,36,{round(H*0.075)},1
Style: StampSub,DejaVu Sans,{max(14, round(font_stamp*0.72))},&H00EFEFEF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,2.0,0,1,1.8,1.0,7,36,36,{round(H*0.075)+round(font_stamp*1.25)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]

    # Sleek top-left archival date stamps (fade in & out cleanly)
    stamps = [
        (0.35, 5.20, "SERPUKHOV-15", "SEPT 26, 1983 · 00:15 MOSCOW TIME"),
        (15.65, 22.00, "OKO SATELLITE ALERT", "5 MISSILES REPORTED"),
        (68.20, 74.00, "LATER INVESTIGATION", "SUNLIGHT ON HIGH-ALTITUDE CLOUDS"),
        (83.85, 89.80, "1998–1999", "THE STORY REACHED THE WORLD"),
    ]
    for a, b, main_t, sub_t in stamps:
        lines.append(f"Dialogue: 2,{fmt_ass_time(a)},{fmt_ass_time(b)},Stamp,,0,0,0,,{{\\fad(350,350)}}{main_t}\n")
        lines.append(f"Dialogue: 2,{fmt_ass_time(a)},{fmt_ass_time(b)},StampSub,,0,0,0,,{{\\fad(350,350)}}{sub_t}\n")

    # Group words into punchy 3-4 word chunks (break on punctuation gaps > 0.28s)
    chunks, cur = [], []
    for i, w in enumerate(WORDS):
        cur.append(w)
        nxt_gap = (WORDS[i + 1]["start"] - w["end"]) if i + 1 < len(WORDS) else 99.0
        txt_len = sum(len(x["text"]) for x in cur)
        if len(cur) >= 4 or txt_len >= 22 or nxt_gap > 0.28:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)

    for ci, ch in enumerate(chunks):
        st = ch[0]["start"]
        en = ch[-1]["end"] + 0.08
        if ci + 1 < len(chunks):
            en = min(en, chunks[ci + 1][0]["start"])
        # Highlight key dramatic words in signature documentary yellow (#FFD646 -> ASS &H0046D6FF&)
        key_words = {"midnight", "bunker", "moscow", "alarm", "silence", "oko", "nuclear", "missile",
                     "second", "third", "fourth", "fifth", "petrov", "forty-four", "protocol",
                     "retaliate", "five", "hundreds", "nothing", "false", "dark", "minutes",
                     "sunlight", "clouds", "saved", "reprimand", "fifteen", "gut"}
        parts = []
        for w in ch:
            clean = w["text"].lower().strip(".,?!:;\"'")
            if clean in key_words:
                parts.append(f"{{\\c&H0046D6FF&}}{w['text'].upper()}{{\\c&H00FFFFFF&}}")
            else:
                parts.append(w["text"].upper())
        text = " ".join(parts)
        lines.append(f"Dialogue: 1,{fmt_ass_time(st)},{fmt_ass_time(en)},Cap,,0,0,0,,{text}\n")

    with open(path, "w", encoding="utf8") as f:
        f.writelines(lines)
    print(f"Wrote {len(chunks)} caption chunks to {path}")

def build_ambient_wav(path, sr=24000):
    """Synthesize a subtle dark Cold War bunker drone + quiet muffled clock tick during tension."""
    n = int(DUR * sr)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            t = i / sr
            # Very soft low sub-drone (55Hz + 82.5Hz + gentle slow breathing)
            lfo = 0.72 + 0.28 * math.sin(2 * math.pi * 0.11 * t)
            # Lift drone warmth slightly during dawn/archive ending (68s+)
            tension = 1.0 if t < 68.0 else max(0.45, 1.0 - (t - 68.0) * 0.03)
            drone = (0.48 * math.sin(2 * math.pi * 55.0 * t) +
                     0.26 * math.sin(2 * math.pi * 82.41 * t) +
                     0.14 * math.sin(2 * math.pi * 110.0 * t)) * lfo * tension
            # Quiet heartbeat / radar tick during 15.5–22.5s (five missiles) and 43–68s (waiting)
            tick = 0.0
            if (15.5 <= t <= 22.4) or (43.0 <= t <= 49.0) or (60.5 <= t <= 68.0):
                dt = t % 1.0
                if dt < 0.06:
                    tick = 0.45 * math.exp(-dt * 75.0) * math.sin(2 * math.pi * 620.0 * dt)
            # Soft alarm blip once at 1.8s–4.8s
            ping = 0.0
            if 2.0 <= t <= 4.5:
                dt = (t - 2.0) % 1.25
                if dt < 0.25:
                    ping = 0.16 * math.exp(-dt * 9.0) * math.sin(2 * math.pi * 880.0 * dt)
            # Smooth fade in/out
            env = min(1.0, t / 1.5) * min(1.0, (DUR - t) / 2.5)
            val = max(-1.0, min(1.0, (drone * 0.16 + tick * 0.22 + ping * 0.20) * env))
            frames += struct.pack("<h", int(val * 32767))
        wf.writeframes(frames)
    print(f"Wrote ambient bed ({DUR:.1f}s) to {path}")

def main():
    ass_path = os.path.join(HERE, "captions.ass")
    amb_path = os.path.join(HERE, "ambient.wav")
    build_ass(ass_path)
    build_ambient_wav(amb_path)

    # Confirm frames exist
    pngs = sorted(f for f in os.listdir(FRAMES_DIR) if f.endswith(".png"))
    print(f"Found {len(pngs)} PNG frames in {FRAMES_DIR} (first={pngs[0] if pngs else None}, last={pngs[-1] if pngs else None})")
    if not pngs:
        sys.exit("No PNG frames found!")

    # Escape path for ffmpeg ass filter
    ass_esc = ass_path.replace("\\", "/").replace(":", "\\:")
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(VFPs),
        "-pattern_type", "glob",
        "-i", os.path.join(FRAMES_DIR, "frame_*.png"),
        "-i", VOICE_MP3,
        "-i", amb_path,
        "-filter_complex",
        f"[0:v]subtitles='{ass_esc}',format=yuv420p[v];"
        f"[1:a]volume=1.0,apad=whole_dur={DUR:.2f}[voice];"
        f"[2:a]volume=0.85[amb];"
        f"[voice][amb]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest",
        OUT_MP4,
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    sz_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"DONE: {OUT_MP4} ({sz_mb:.2f} MB)")

if __name__ == "__main__":
    main()
