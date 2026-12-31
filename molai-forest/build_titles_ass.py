"""build_titles_ass.py: builds sleek beat-locked cinematic title cards for Molai Forest (9:16 Reels)."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = int(sys.argv[1]), int(sys.argv[2])
OUT_ASS = sys.argv[3]
SPEC = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf8"))

def fmt(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

f_main = max(32, round(W * 0.088))
f_sub = max(18, round(W * 0.036))
lines = [f"""[Script Info]
Title: Molai Forest
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,DejaVu Sans,{f_main},&H00FFFFFF,&H0046D6FF,&H00000000,&H99000000,-1,0,0,0,100,100,3.5,0,1,3.2,2.0,2,42,42,{round(H*0.21)},1
Style: Sub,DejaVu Sans,{f_sub},&H0078D6FF,&H00FFFFFF,&H00000000,&H99000000,-1,0,0,0,100,100,4.0,0,1,2.2,1.5,2,42,42,{round(H*0.175)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""]

for s in SPEC["shots"]:
    st = s.get("stamp")
    if not st or not st[0]:
        continue
    a = float(s["start"]) + 0.35
    b = min(float(s["end"]) - 0.35, a + 4.2)
    if b <= a:
        continue
    lines.append(f"Dialogue: 2,{fmt(a)},{fmt(b)},Main,,0,0,0,,{{\\fad(320,420)}}{st[0]}\n")
    if len(st) > 1 and st[1]:
        lines.append(f"Dialogue: 2,{fmt(a+0.12)},{fmt(b)},Sub,,0,0,0,,{{\\fad(320,420)}}{st[1]}\n")

with open(OUT_ASS, "w", encoding="utf8") as f:
    f.writelines(lines)
print(f"Wrote {OUT_ASS} ({len(lines)-1} events)")
