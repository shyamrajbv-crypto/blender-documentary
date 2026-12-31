"""inside.py: the part that runs inside Blender. kit.py starts it, nobody else has to."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import bpy, contextlib, io, json, runpy
from mathutils import Matrix, Vector
import look, people, rooms, settings, things
A = sys.argv[sys.argv.index("--") + 1:]
SIZES = dict(door=((.61, .95), (1.95, 2.15)), sill=(.6, 1.1), height=(2.2, 6.))      # metres: width and height of a door, lower edge of a window, height of a room


def sizes(P):
    """Real sizes: one door that is too small turns the whole room into a toy."""
    bad = [f"room {k}: {r.get('height', 2.7)} m high" for k, r in P["rooms"].items() if not SIZES["height"][0] <= r.get("height", 2.7) <= SIZES["height"][1]]
    for o in P.get("openings", []):
        if o.get("kind") == "door": bad += [f"door in {o['room']}: {w} {o[w]} m, real ones have {a} to {b}" for w, (a, b) in zip(("width", "height"), SIZES["door"]) if not a <= o[w] <= b]
        if o.get("kind") == "window" and not SIZES["sill"][0] <= o.get("sill", 0) <= SIZES["sill"][1]: bad.append(f"window in {o['room']}: begins {o.get('sill', 0)} m above the floor, usual is {SIZES['sill'][0]} to {SIZES['sill'][1]}")
    return bad


def build(plan, out):
    P = json.load(open(plan, encoding="utf8")); bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False); S = bpy.context.scene
    R = rooms.make(P)
    for k, l in P.get("lamps", {}).items(): look.lamp("LAMP " + k, l.get("kind", "AREA"), l["at"], l["to"], l["watt"], l.get("color", (1, 1, 1)), l.get("size", .3), spot=l.get("spot", 40))
    c = P["camera"]; cam = look.camera(c["from"], c["looking_at"], c.get("lens", 50)); S.frame_start, S.frame_end = 1, round(c.get("seconds", 5) * 24)
    if "to" in c: look.move(cam, (c["from"], c["looking_at"]), (c["to"], c.get("to_looking_at", c["looking_at"])), 1, S.frame_end)
    look.quiet(P.get("night", (.009, .012, .014))); S.render.fps = 24; bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=out)
    for x in sizes(P) + R["problems"]: print("PROBLEM", x)
    print("BUILT", out)


def show(blend):
    """What is in the file, for somebody who cannot see it."""
    bpy.ops.wm.open_mainfile(filepath=blend); S = bpy.context.scene; print(f"FILM pictures {S.frame_start} to {S.frame_end}, 24 in a second. x = to the right, y = away from the camera, z = up, metres.")
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type == "MESH" and not o.parent or o.type == "EMPTY":
            try: a, b = rooms.bounds(o)
            except ValueError: continue
            print(f"THING {o.name} | from {[round(float(v), 2) for v in a]} to {[round(float(v), 2) for v in b]}")
        elif o.type == "LIGHT": print(f"LIGHT {o.name} | {o.data.type} {o.data.energy:g} W | at {[round(v, 2) for v in o.matrix_world.translation]}")
        elif o.type == "CAMERA": print(f"CAMERA {o.name} | at {[round(v, 2) for v in o.matrix_world.translation]} | lens {o.data.lens:g}")


def change(blend, script, out):
    bpy.ops.wm.open_mainfile(filepath=blend); 
    with contextlib.redirect_stdout(said := io.StringIO()): runpy.run_path(script, {"bpy": bpy, "look": look, "rooms": rooms, "people": people, "Vector": Vector, "Matrix": Matrix})
    for l in said.getvalue().splitlines(): print("SAYS", l)
    bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=out); print("CHANGED", out)


def style(blend, out, kind, *args):
    bpy.ops.wm.open_mainfile(filepath=blend)
    if kind == "mood": look.mood(" ".join(args))
    elif kind == "camera": look.shot(" ".join(args))
    else:
        try:
            title, x, y, z, *options = args
            yaw, size = map(float, options + ["0", ".12"][len(options):])
            stand = tuple(map(float, (x, y, z)))
        except ValueError: raise settings.Missing('Use title FILE.blend "PLACE, TIME" X Y Z [YAW SIZE].')
        s = bpy.context.scene
        place, _, time = title.partition(", ")
        letters = look.label(place, time, stand=stand, yaw=yaw, size=size, start=s.frame_start, end=s.frame_start+15)
        warnings = look.readable(letters, s.camera, (s.frame_start, (s.frame_start+s.frame_end)//2, s.frame_end))
        if warnings: raise settings.Missing(f"Title at picture {warnings[0][0]} {warnings[0][2]}. Adjust its position or size.")
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("CHANGED", out)


def man(blend, out, clip, *args):
    people.needs(clip)
    bpy.ops.wm.open_mainfile(filepath=blend)
    with contextlib.redirect_stdout(said := io.StringIO()):
        if not args and clip in ("walk", "sit", "rise", "seated", "read", "call") and os.path.basename(blend) == "free_room.blend":
            living_room(clip)
        elif not args and clip in ("seated","write","drink","read","screen") and "DESK" in bpy.context.scene.objects and "TASK LAMP" in bpy.context.scene.objects:
            people.play(clip, (2.45,2.65), "S")
        else:
            try:
                x, y, face, *timing = args
                first, speed, z = timing + ["1", "1", "0"][len(timing):]
                at, first, speed = (float(x), float(y), float(z)), int(first), float(speed)
            except ValueError: raise settings.Missing("Use man FILE.blend CLIP X Y FACE [FIRST SPEED Z].")
            people.play(clip, at, face, first, speed)
    for line in said.getvalue().splitlines(): print("SAYS", line)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("CHANGED", out)


def living_room(clip):
    """The same hat, table, lamp and telephone in every shot, so they can be cut together."""
    objects = bpy.data.objects
    objects["YELLOW THING (swap me)"].location = (.313, 1.77, .451)
    for name in ("CUP", "SAUCER", "TELEPHONE"):
        for o in (objects[name], *objects[name].children_recursive): o.hide_render = o.hide_viewport = True
    objects["SIDE TABLE"].location.y -= .065
    objects["LAMP (move me)"].location.xy = (2.54, 2.26)
    chair = (1.865, 1.689, .0074), -68
    if clip != "call": people.telephone(*chair)
    people.play(clip, *(((.78, 4.55, 0), "S") if clip == "walk" else chair))
    wide = clip in ("sit", "rise")
    aim = (1.15, 2.6, .95) if clip == "walk" else (1.99, 1.48, .84) if wide else (2.12, 1.76, .94)
    start = (2.3, -3.6, 1.7) if clip == "walk" else (2.65, -2.9, 1.45) if wide else (3.78, .1, 1.29)
    if clip == "walk": look.lamp("Door fill", "AREA", (1.7, 1.4, 2.2), (.78, 3., 1.2), 18, (.84, .89, 1), .8)
    else: look.lamp("Soft reflection", "AREA", (2.2, .42, 1.85), aim, 9, (.84, .89, 1), 1.3)
    cam = look.camera(start, aim, 42 if clip == "walk" else 38 if wide else 44, 5.6)
    look.move(cam, (start, aim), (Vector(start).lerp(Vector(aim), .06 if clip == "walk" else .11), aim), 1, bpy.context.scene.frame_end)


def ready(blend, w, h, samples):
    bpy.ops.wm.open_mainfile(filepath=blend); look.cycles(int(w), int(h), int(samples)); S = bpy.context.scene; print("DRAWS WITH", "the graphics card" if S.cycles.device == "GPU" else "the processor, that is slow"); return S


def picture(blend, out, at, w, h, samples):
    S = ready(blend, w, h, samples); i = S.render.image_settings; i.media_type = "IMAGE"; i.file_format = "PNG"; S.frame_set(int(at)); S.render.filepath = out; bpy.ops.render.render(write_still=True); print("PICTURE", out)


def film(blend, out, step, w, h, samples):
    S = ready(blend, w, h, samples); i = S.render.image_settings; i.media_type = "VIDEO"; i.file_format = "FFMPEG"; f = S.render.ffmpeg; f.format = "MPEG4"; f.codec = "H264"; f.constant_rate_factor = "HIGH"
    S.frame_step = int(step); S.render.fps = 24 // int(step); S.render.use_file_extension = False; S.render.filepath = out; bpy.ops.render.render(animation=True); print("FILM", out)


try: dict(build=build, show=show, change=change, style=style, man=man, picture=picture, film=film)[A[0]](*A[1:])
except settings.Missing as e: print("PROBLEM", e, flush=True); os._exit(1)
except Exception: import traceback; traceback.print_exc(); print("CRASHED"); sys.stdout.flush(); os._exit(1)
