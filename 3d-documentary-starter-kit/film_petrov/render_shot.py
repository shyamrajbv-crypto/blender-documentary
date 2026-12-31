"""render_shot.py: runs inside Blender to build & render one 9:16 shot from shots.json.

Usage:
  blender -b --python-exit-code 1 -P film_petrov/render_shot.py -- <shot_id> <mode> [outdir]
    mode: proof | draft | final
"""
import json, math, os, runpy, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
KIT_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(KIT_ROOT, "kit"))
sys.dont_write_bytecode = True

import bpy
from mathutils import Matrix, Vector
import look, people, rooms, settings, things

ARGS = sys.argv[sys.argv.index("--") + 1:]
SHOT_ID, MODE = ARGS[0], ARGS[1]
OUT_DIR = ARGS[2] if len(ARGS) > 2 else os.path.join(HERE, "out", MODE)
os.makedirs(OUT_DIR, exist_ok=True)

SPEC = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf8"))
FPS = int(SPEC["fps"])
SHOT = next(s for s in SPEC["shots"] if s["id"] == SHOT_ID)

def living_room_setup(clip):
    objects = bpy.data.objects
    objects["YELLOW THING (swap me)"].location = (.313, 1.77, .451)
    for name in ("CUP", "SAUCER", "TELEPHONE"):
        for o in (objects[name], *objects[name].children_recursive):
            o.hide_render = o.hide_viewport = True
    objects["SIDE TABLE"].location.y -= .065
    objects["LAMP (move me)"].location.xy = (2.54, 2.26)
    chair = (1.865, 1.689, .0074), -68
    if clip != "call":
        people.telephone(*chair)
    people.play(clip, *(((.78, 4.55, 0), "S") if clip == "walk" else chair))

def build_room(room_path):
    full = os.path.join(KIT_ROOT, room_path)
    if room_path.endswith(".json"):
        P = json.load(open(full, encoding="utf8"))
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)
        S = bpy.context.scene
        rooms.make(P)
        for k, l in P.get("lamps", {}).items():
            look.lamp("LAMP " + k, l.get("kind", "AREA"), l["at"], l["to"],
                      l["watt"], l.get("color", (1, 1, 1)), l.get("size", .3),
                      spot=l.get("spot", 40))
        look.quiet(P.get("night", (.009, .012, .014)))
        S.render.fps = FPS
    else:
        bpy.ops.wm.open_mainfile(filepath=full)

def setup_scene():
    t0 = time.time()
    build_room(SHOT["room"])
    S = bpy.context.scene
    S.render.fps = FPS
    dur_s = float(SHOT["end"]) - float(SHOT["start"])
    total_frames = max(1, round(dur_s * FPS))
    S.frame_start = 1
    S.frame_end = total_frames

    # Place character if requested
    clip = SHOT.get("clip")
    if clip:
        if SHOT.get("custom_script"):
            script_path = os.path.join(KIT_ROOT, SHOT["custom_script"])
            runpy.run_path(script_path, {"bpy": bpy, "look": look, "rooms": rooms, "people": people, "Vector": Vector, "Matrix": Matrix})
        elif SHOT["room"].endswith("free_room.blend"):
            living_room_setup(clip)
        elif SHOT["room"].endswith("office.blend") and not SHOT.get("clip_args"):
            people.play(clip, (2.45, 2.65), "S")
        else:
            x, y, face = SHOT["clip_args"]
            people.play(clip, (float(x), float(y), 0.0), face, 1, 1.0)
        # Re-apply intended shot duration so cuts match narration exactly
        S.frame_start = 1
        S.frame_end = total_frames

    # Apply mood AFTER character/script setup (never compounds because look.mood stores base watts)
    if SHOT.get("mood"):
        look.mood(SHOT["mood"])

    # Remove existing cameras or override active camera for exact 9:16 framing
    c = SHOT["cam"]
    cam = look.camera(c["at"], c["aim"], c.get("lens", 32), fstop=5.6)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36.0
    if "to_at" in c:
        look.move(cam, (c["at"], c["aim"]), (c["to_at"], c.get("to_aim", c["aim"])), 1, total_frames)
    cam.data.dof.focus_distance = (Vector(c["aim"]) - Vector(c["at"])).length
    S.camera = cam

    # Configure render resolution & samples
    if MODE == "proof":
        w, h, samples = 360, 640, 28
    elif MODE == "draft":
        w, h, samples = 540, 960, 32
    elif MODE == "final":
        w, h, samples = 1080, 1920, 72
    else:
        raise ValueError(f"Unknown mode: {MODE}")

    look.cycles(w, h, samples)
    S.cycles.adaptive_threshold = 0.03 if MODE != "final" else 0.02
    S.render.fps = FPS
    print(f"SHOT {SHOT_ID} | {SHOT['room']} | mood={SHOT.get('mood')} | clip={clip} | {w}x{h} @ {samples}spp | frames=1..{total_frames} | setup={time.time()-t0:.1f}s", flush=True)
    return S

def main():
    t0 = time.time()
    S = setup_scene()
    if MODE == "proof":
        pt = float(SHOT.get("proof_t", (float(SHOT["end"]) - float(SHOT["start"])) / 2.0))
        frame = max(1, min(S.frame_end, int(pt * FPS) + 1))
        S.frame_set(frame)
        out = os.path.join(OUT_DIR, f"{SHOT_ID}.png")
        S.render.image_settings.media_type = "IMAGE"
        S.render.image_settings.file_format = "PNG"
        S.render.filepath = out
        bpy.ops.render.render(write_still=True)
        print(f"DEVICE {'GPU' if S.cycles.device == 'GPU' else 'CPU'} | PROOF {out} | frame={frame} | total={time.time()-t0:.1f}s", flush=True)
    else:
        out = os.path.join(OUT_DIR, f"{SHOT_ID}.mp4")
        S.render.image_settings.media_type = "VIDEO"
        S.render.image_settings.file_format = "FFMPEG"
        f = S.render.ffmpeg
        f.format = "MPEG4"
        f.codec = "H264"
        f.constant_rate_factor = "MEDIUM" if MODE == "draft" else "HIGH"
        S.frame_step = 2 if MODE == "draft" else 1
        S.render.fps = FPS // S.frame_step
        S.render.use_file_extension = False
        S.render.filepath = out
        bpy.ops.render.render(animation=True)
        print(f"DEVICE {'GPU' if S.cycles.device == 'GPU' else 'CPU'} | VIDEO {out} | total={time.time()-t0:.1f}s", flush=True)

try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.stdout.flush()
    os._exit(1)
