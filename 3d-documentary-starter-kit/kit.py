"""kit.py: the starter kit from the command line. Needs Python 3.10 or newer and Blender 5.2 or newer, nothing else.
python kit.py show    free_room.blend                    what is in the file: things, sizes, lights, camera
python kit.py picture free_room.blend [second] [WxH]     one picture  -> pictures/
python kit.py change  free_room.blend edit.py            runs your script in the file and saves a NEW file (free_room_2.blend)
python kit.py mood    rooms/office.blend cold morning    night lamp | cold morning | blue night | old archive
python kit.py camera  rooms/office.blend above           slow closer | slow back | sideways | above
python kit.py title   FILE.blend "MADRID, 23:40" X Y Z [YAW SIZE]   fading letters, metres and degrees
python kit.py man                                        list the twelve shots and the furniture they need
python kit.py man     free_room.blend call               a framed shot in the armchair
python kit.py man     rooms/office.blend write           at the desk (also drink, read, screen or seated)
python kit.py man     FILE.blend CLIP X Y FACE [FIRST SPEED Z]   metres, compass or degrees from east
python kit.py build   rooms/kitchen.json                 room from a plan -> rooms/kitchen.blend, the next time kitchen_2.blend (loads the free models it needs)
python kit.py draft   rooms/kitchen.blend                small film, every second picture: look at this first
python kit.py film    rooms/kitchen.blend [WxH]          the finished film, 1920x1080
python kit.py words   voice.wav                          the start of every word -> voice.words.json (needs: pip install faster-whisper)
python kit.py find    chair                              free models with this word on polyhaven.com, with their size
python kit.py get     model|surface NAME                 one free model or surface from polyhaven.com"""
import json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "kit")); sys.dont_write_bytecode = True
import people, polyhaven, settings


def blender(*a):
    """Runs inside.py in Blender without a window. Shows only our own lines."""
    t = time.time(); p = subprocess.run([settings.blender(), "-b", "--python-exit-code", "1", "-P", settings.ROOT + "kit/inside.py", "--", *map(str, a)], capture_output=True, text=True, encoding="utf8", errors="replace"); s = p.stdout + p.stderr
    if p.returncode and any(l.startswith("PROBLEM ") for l in s.splitlines()):
        sys.exit(next(l for l in s.splitlines() if l.startswith("PROBLEM ")))
    print("\n".join(l for l in s.splitlines() if re.match(r"PROBLEM|BUILT|FILM|THING|LIGHT|CAMERA|CHANGED|DRAWS|PICTURE|SAYS", l)))
    if p.returncode: sys.exit(s[-3000:])
    print(f"{time.time() - t:.0f} seconds")


def file(p, end):
    if not os.path.isfile(p) or not p.endswith(end): sys.exit(f"{p} is not a {end} file that is there.")
    return os.path.abspath(p).replace("\\", "/")


def new(p):
    """free_room.blend -> free_room_2.blend, _3, ...: nothing is ever written over."""
    s = re.sub(r"_\d+$", "", p[:-6]); n = 2
    while os.path.exists(f"{s}_{n}.blend"): n += 1
    return f"{s}_{n}.blend"


def main(A):
    if not A or A == ["--help"]: return print(__doc__)
    if A == ["man"]:
        for clip in people.CLIPS: print(people.needs(clip))
        return
    if len(A) < 2: sys.exit(__doc__)
    do, f, rest = A[0], A[1], A[2:]; size = next((x.split("x") for x in rest if re.fullmatch(r"\d+x\d+", x)), None); name = os.path.splitext(os.path.basename(f))[0]; stamp = time.strftime("%H%M%S"); os.makedirs(settings.PICTURES, exist_ok=True)
    if do == "show": blender("show", file(f, ".blend"))
    elif do in ("mood","camera","title") and rest:
        f = file(f, ".blend")
        blender("style", f, new(f), do, *rest)
    elif do == "man" and rest:
        f = file(f, ".blend")
        blender("man", f, new(f), *rest)
    elif do == "build": f = file(f, ".json"); polyhaven.plan(json.load(open(f, encoding="utf8"))); blender("build", f, new(f[:-5] + ".blend") if os.path.exists(f[:-5] + ".blend") else f[:-5] + ".blend")
    elif do == "change" and rest: f = file(f, ".blend"); blender("change", f, file(rest[0], ".py"), new(f))
    elif do == "picture": s = next((float(x) for x in rest if re.fullmatch(r"\d+(\.\d+)?", x)), 0); blender("picture", file(f, ".blend"), f"{settings.PICTURES}/{name}_{s:g}s_{stamp}.png", int(s * 24) + 1, *(size or (960, 540)), 64)
    elif do == "draft": blender("film", file(f, ".blend"), f"{settings.PICTURES}/{name}_draft_{stamp}.mp4", 2, *(size or (480, 270)), 32)
    elif do == "film": blender("film", file(f, ".blend"), f"{settings.PICTURES}/{name}_film_{stamp}.mp4", 1, *(size or (1920, 1080)), 96)
    elif do == "words": import words; words.words(f)
    elif do == "find": polyhaven.find(f)
    elif do == "get" and rest: polyhaven.get(f, rest[0])
    else: sys.exit(__doc__)


if __name__ == "__main__": main(sys.argv[1:])
