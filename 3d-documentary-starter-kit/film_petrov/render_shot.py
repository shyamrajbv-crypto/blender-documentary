"""render_shot.py: runs inside Blender to build & render one 9:16 shot (or frame chunk) from shots.json.

Usage:
  Proof still:
    blender -b --python-exit-code 1 -P film_petrov/render_shot.py -- <shot_id> proof <outdir>
  Chunked PNG frames (for 20-worker balanced GitHub Actions matrix):
    blender -b --python-exit-code 1 -P film_petrov/render_shot.py -- <shot_id> draft_chunk <outdir> <step> <local_frames_csv_or_range>
    (or via JSON manifest: --manifest <manifest.json> <worker_idx> <mode> <outdir>)
"""
import json, math, os, runpy, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
KIT_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(KIT_ROOT, "kit"))
sys.dont_write_bytecode = True

import bpy
from mathutils import Matrix, Vector
import look, people, rooms, settings, things

SPEC = json.load(open(os.path.join(HERE, "shots.json"), encoding="utf8"))
FPS = int(SPEC["fps"])
SHOTS_BY_ID = {s["id"]: s for s in SPEC["shots"]}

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

def setup_scene(shot, mode):
    t0 = time.time()
    build_room(shot["room"])
    S = bpy.context.scene
    S.render.fps = FPS
    dur_s = float(shot["end"]) - float(shot["start"])
    total_frames = max(1, round(dur_s * FPS))
    S.frame_start = 1
    S.frame_end = total_frames

    clip = shot.get("clip")
    if clip:
        if shot.get("custom_script"):
            script_path = os.path.join(KIT_ROOT, shot["custom_script"])
            runpy.run_path(script_path, {"bpy": bpy, "look": look, "rooms": rooms, "people": people, "Vector": Vector, "Matrix": Matrix})
        elif shot["room"].endswith("free_room.blend"):
            living_room_setup(clip)
        elif shot["room"].endswith("office.blend") and not shot.get("clip_args"):
            people.play(clip, (2.45, 2.65), "S")
        else:
            x, y, face = shot["clip_args"]
            people.play(clip, (float(x), float(y), 0.0), face, 1, 1.0)
        S.frame_start = 1
        S.frame_end = total_frames

    if shot.get("mood"):
        look.mood(shot["mood"])

    c = shot["cam"]
    cam = look.camera(c["at"], c["aim"], c.get("lens", 36), fstop=5.6)
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36.0
    if "to_at" in c:
        look.move(cam, (c["at"], c["aim"]), (c["to_at"], c.get("to_aim", c["aim"])), 1, total_frames)
    cam.data.dof.focus_distance = (Vector(c["aim"]) - Vector(c["at"])).length
    S.camera = cam

    if mode == "proof":
        w, h, samples = 360, 640, 28
        thresh, bounces, diff_bounces = 0.03, 8, 4
    elif mode == "draft":
        w, h, samples = 540, 960, 16
        thresh, bounces, diff_bounces = 0.04, 6, 3
    elif mode == "final":
        w, h, samples = 1080, 1920, 72
        thresh, bounces, diff_bounces = 0.02, 8, 4
    else:
        raise ValueError(f"Unknown mode: {mode}")

    look.cycles(w, h, samples)
    S.cycles.adaptive_threshold = thresh
    S.cycles.max_bounces = bounces
    S.cycles.diffuse_bounces = diff_bounces
    S.render.image_settings.media_type = "IMAGE"
    S.render.image_settings.file_format = "PNG"
    S.render.use_file_extension = True
    S.render.fps = FPS
    print(f"SHOT {shot['id']} | {shot['room']} | mood={shot.get('mood')} | clip={clip} | {w}x{h} @ {samples}spp | frames=1..{total_frames} | setup={time.time()-t0:.1f}s", flush=True)
    return S

def run_manifest(manifest_path, worker_idx, mode, out_dir):
    t_all = time.time()
    tasks = json.load(open(manifest_path, encoding="utf8"))[str(worker_idx)]
    # Group consecutive frames by shot_id so each Blender scene is built only once per shot!
    by_shot = {}
    for item in tasks:
        by_shot.setdefault(item["shot_id"], []).append(item)
    done = 0
    for shot_id, items in by_shot.items():
        shot = SHOTS_BY_ID[shot_id]
        S = setup_scene(shot, mode)
        t_shot = time.time()
        for item in items:
            S.frame_set(int(item["local_frame"]))
            out = os.path.join(out_dir, f"frame_{int(item['global_idx']):05d}.png")
            S.render.filepath = out[:-4]  # Blender appends .png
            bpy.ops.render.render(write_still=True)
            done += 1
        print(f"CHUNK {shot_id} | rendered={len(items)} | elapsed={time.time()-t_shot:.1f}s", flush=True)
    print(f"WORKER {worker_idx} DONE | frames={done} | total={time.time()-t_all:.1f}s", flush=True)

def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "--manifest":
        _, manifest_path, worker_idx, mode, out_dir = args[:5]
        os.makedirs(out_dir, exist_ok=True)
        run_manifest(manifest_path, int(worker_idx), mode, out_dir)
        return

    shot_id, mode = args[0], args[1]
    out_dir = args[2] if len(args) > 2 else os.path.join(HERE, "out", mode)
    os.makedirs(out_dir, exist_ok=True)
    shot = SHOTS_BY_ID[shot_id]
    t0 = time.time()
    S = setup_scene(shot, mode)
    if mode == "proof":
        pt = float(shot.get("proof_t", (float(shot["end"]) - float(shot["start"])) / 2.0))
        frame = max(1, min(S.frame_end, int(pt * FPS) + 1))
        S.frame_set(frame)
        out = os.path.join(out_dir, f"{shot_id}")
        S.render.filepath = out
        bpy.ops.render.render(write_still=True)
        print(f"DEVICE {'GPU' if S.cycles.device == 'GPU' else 'CPU'} | PROOF {out}.png | frame={frame} | total={time.time()-t0:.1f}s", flush=True)
    else:
        raise ValueError("Use --manifest for chunked draft/final rendering.")

try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.stdout.flush()
    os._exit(1)
