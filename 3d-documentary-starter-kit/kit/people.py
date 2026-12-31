"""One baked shot at 24 fps. Local +X is forward and +Y is his left."""
import math
import settings

CLIPS = dict(stand=144, walk=91, sit=86, rise=70, seated=144, call=144, drink=108, read=144,
             talk=144, look=120, write=144, screen=144)
STANDING = ("stand", "walk", "talk", "look")
ARMS = ("sit", "rise", "call")
SEAT = "Seat centre at the mark, height 0.46 m"
NOTES = dict(stand="Standing, breathing", walk="Standing, walks 2.84 m forward",
             sit="Standing 0.50 m ahead of the chair to sitting", rise="Sitting to standing 0.50 m ahead",
             seated="Sitting, breathing", call="Sitting, receiver at left ear", drink="Sitting, cup in right hand",
             read="Sitting, letter in both hands", talk="Standing, explaining with both hands",
             look="Standing, looking slowly around the room",
             write="Sitting, writing on a sheet with a pen in his right hand",
             screen="Sitting, looking at the phone in his right hand")


def needs(clip):
    if clip not in CLIPS: raise settings.Missing(f'Unknown clip "{clip}", choose from {", ".join(CLIPS)}.')
    note = NOTES[clip]
    if clip not in STANDING:
        note += ". " + SEAT + (", arms 0.625 m high and 0.315 m each side" if clip in ARMS else ", clear space for his elbows")
    if clip in ("drink", "write"): note += ". Table edge 0.34 m ahead, top 0.75 m high"
    if clip == "write": note += ", clear 0.44 m wide by 0.32 m deep"
    if clip == "call": note += ". Clear side table 0.30 m square or larger, top 0.551 m high, 0.64 m left and 0.12 m back"
    return f"{clip:7} {CLIPS[clip]/24:.2f} s  {note}."


def play(clip, at, face="S", first=1, speed=1):
    """Add an independent man. at = floor (x, y[, z]), face = compass or degrees from east."""
    import bpy
    from mathutils import Vector
    note = needs(clip)
    try:
        yaw = math.radians(float(dict(E=0, N=90, W=180, S=-90).get(face, face)))
        x, y, z = (*at, 0) if len(at) == 2 else at
        if not all(math.isfinite(v) for v in (x, y, z, yaw)): raise ValueError
    except (TypeError, ValueError):
        raise settings.Missing("Give a floor point in metres and a direction E, N, W, S or degrees from east.")
    if not isinstance(first, int) or first < 1: raise settings.Missing("The first picture must be a positive whole number.")
    if not .85 <= speed <= 1.15: raise settings.Missing("Keep speed between 0.85 and 1.15 for a natural movement.")
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    front = Vector((math.cos(yaw), math.sin(yaw), 0))
    left = Vector((-front.y, front.x, 0))
    def point(a, b, h): return Vector((x, y, z+h)) + a*front + b*left
    def top(a, b, height, label, tolerance=.015):
        p = point(a, b, height)
        ok, hit, _, _, obj, _ = scene.ray_cast(dg, p + Vector((0,0,.32)), (0,0,-1), distance=.55)
        if not ok or abs(hit.z-p.z) > tolerance:
            found = f"found {obj.name} at {hit.z:.3f}" if ok else "nothing there"
            raise settings.Missing(f"{clip} needs {label} at ({p.x:.3f}, {p.y:.3f}) with top z={p.z:.3f} m, {found}.")
    if clip not in STANDING:
        top(0, 0, .46, "a clear seat")
        if clip in ARMS:
            for b in (-.315, .315): top(.12, b, .625, "an armrest", .03)
        if clip == "call":
            for a in (-.22, -.02):
                for b in (.54, .74): top(a, b, .551, "a clear side table", .004)
        if clip in ("drink", "write"):
            for b in (-.22, .22): top(.38, b, .75, "a dining table")
            if clip == "write":
                for a in (.38, .52, .65):
                    for b in (-.14, 0, .14): top(a, b, .75, "a clear writing table", .001)
            if scene.ray_cast(dg, point(.26,0,.83), (0,0,-1), distance=.12)[0]:
                raise settings.Missing("Move the near table edge to 0.34 m in front of the seat.")
    length = 2.84 if clip == "walk" else .85 if clip in ("sit","rise") else .25
    for b in (-.25, 0, .25):
        for h in ((.22,.72,1.35) if clip in STANDING else (1.05,)):
            ok, hit, _, _, obj, _ = scene.ray_cast(dg, point(-.18,b,h), front, distance=length+.4)
            if ok: raise settings.Missing(f"{obj.name} blocks {clip} near ({hit.x:.2f}, {hit.y:.2f}), move the mark or change direction.")
    others = any(o.get("man_clip") for o in scene.objects)
    with bpy.data.libraries.load(settings.ROOT + "free_man.blend") as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith(("Man", "MAN (", clip + " / "))]
        dst.actions = [clip]
    group = bpy.data.collections.new("Man")
    scene.collection.children.link(group)
    for o in dst.objects:
        group.objects.link(o)
        o.hide_render = o.hide_viewport = False
    rig = next(o for o in dst.objects if o.type == "ARMATURE")
    rig.hide_set(True)
    root = rig.parent
    root["man_clip"] = clip
    root.location = x, y, z
    root.rotation_euler.z = yaw
    action = dst.actions[0]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    actions = [action]
    for o in dst.objects:
        if o == rig: continue
        for owner in (o, getattr(o.data, "shape_keys", None)):
            if owner and owner.animation_data: actions.append(owner.animation_data.action)
    last = first + round((CLIPS[clip]-1)/speed)
    if clip == "write":
        ink = next(o for o in dst.objects if o.name.startswith("write / ink"))
        ink.modifiers["ink"].frame_start = first
        ink.modifiers["ink"].frame_duration = last - first
    for act in actions:
        for curve in act.layers[0].strips[0].channelbags[0].fcurves:
            for key in curve.keyframe_points: key.co.x = first + (key.co.x-1)*(last-first)/(CLIPS[clip]-1)
            curve.update()
    scene.render.fps, scene.render.fps_base = 24, 1
    scene.frame_start = min(first, scene.frame_start) if others else first
    scene.frame_end = max(last, scene.frame_end) if others else last
    scene.frame_set(first)
    print(f"{root.name} pictures {first} to {last}. {note}")
    return root


def telephone(at, face):
    """The telephone of the call shot, hung up, beside a chair at this place."""
    import bpy
    from mathutils import Matrix
    with bpy.data.libraries.load(settings.ROOT + "free_man.blend") as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("call / ")]
    group = bpy.data.collections.new("Telephone")
    bpy.context.scene.collection.children.link(group)
    base = next(o for o in dst.objects if o.type == "EMPTY")
    place = Matrix.Translation(base.location)
    for o in dst.objects:
        group.objects.link(o)
        o.hide_render = o.hide_viewport = False
        for owner in (o, getattr(o.data, "shape_keys", None)):
            if owner: owner.animation_data_clear()
        if getattr(o.data, "shape_keys", None):
            for key in o.data.shape_keys.key_blocks: key.value = 0
        if o.name.startswith("call / receiver"): o.parent, o.matrix_parent_inverse, o.matrix_basis = base, Matrix(), Matrix()
    base.parent = None
    x, y, z = (*at, 0) if len(at) == 2 else at
    base.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(face), 4, "Z") @ place
    return base
