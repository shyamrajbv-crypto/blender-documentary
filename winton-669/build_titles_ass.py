"""build_titles_ass.py: sleek beat-locked cinematic title cards for The Rescue of the 669 (9:16 Reels)."""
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

f_main = max(30, round(W * 0.078))
f_sub = max(18, round(W * 0.036))
lines = [f"""[Script Info]
Title: The Rescue of the 669
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,DejaVu Sans,{f_main},&H00FFFFFF,&H0046D6FF,&H00000000,&HAA000000,-1,0,0,0,100,100,3.2,0,1,3.5,2.0,2,40,40,{round(H*0.205)},1
Style: Sub,DejaVu Sans,{f_sub},&H0078D6FF,&H00FFFFFF,&H00000000,&HAA000000,-1,0,0,0,100,100,3.8,0,1,2.4,1.6,2,40,40,{round(H*0.168)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""]

for s in SPEC["shots"]:
    st = s.get("stamp")
    if not st or not st[0]:
        continue
    a = float(s["start"]) + 0.12
    b = float(s["end"]) - 0.18
    if b <= a:
        continue
    lines.append(f"Dialogue: 2,{fmt(a)},{fmt(b)},Main,,0,0,0,,{{\\fad(160,260)}}{st[0]}\n")
    if len(st) > 1 and st[1]:
        lines.append(f"Dialogue: 2,{fmt(a+0.08)},{fmt(b)},Sub,,0,0,0,,{{\\fad(160,260)}}{st[1]}\n")

with open(OUT_ASS, "w", encoding="utf8") as f:
    f.writelines(lines)
print(f"Wrote {OUT_ASS} ({len(lines)-1} events)")
