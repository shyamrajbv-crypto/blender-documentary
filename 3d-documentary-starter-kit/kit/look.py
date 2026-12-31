"""look.py: light, colour and camera. Colour down everywhere, one warm lamp, one cold light, one yellow thing."""
import bpy, math
from mathutils import Vector


def lamp(name, kind, at, aim, power, color=(1, 1, 1), size=1., size_y=None, spot=40, blend=.5, seen=False):
    l = bpy.data.lights.new(name, kind); l.energy = power; l.color = color; o = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(o); o.location = at
    o.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    if kind == "AREA": l.shape = "RECTANGLE"; l.size = size; l.size_y = size_y or size
    elif kind == "SUN": l.angle = size
    else: l.shadow_soft_size = size
    if kind == "SPOT": l.spot_size = math.radians(spot); l.spot_blend = blend
    o.visible_camera = seen; return o


def mute(keep=.4, dark=1.):
    """Take colour out of everything except materials marked accent, so ONE colour speaks. Works on any scene."""
    for m in bpy.data.materials:
        if not m.use_nodes or m.get("accent") or m.get("muted") or m.get("person"): continue
        T = m.node_tree
        for b in [n for n in T.nodes if n.type == "BSDF_PRINCIPLED"]:
            i = b.inputs["Base Color"]; h = T.nodes.new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = keep; h.inputs["Value"].default_value = dark
            if i.links: T.links.new(i.links[0].from_socket, h.inputs["Color"])
            else: h.inputs["Color"].default_value = i.default_value
            T.links.new(h.outputs[0], i)
        m["muted"] = 1


def world(color, strength=1.):
    w = bpy.data.worlds.new("docu"); w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (*color, 1); b.inputs[1].default_value = strength; bpy.context.scene.world = w; return w


def move(cam, a, b, start, end, soft=.3, even=False):
    """One slow exact move from a to b; a, b = (place, aim). Constant speed in the middle, soft first and last part. even: the picture grows by the same factor every second, for long ways from close to far"""
    k = 1 / (1 - soft); g = (Vector(b[0]) - Vector(b[1])).length / max(.01, (Vector(a[0]) - Vector(a[1])).length); even = even and abs(g - 1) > .05
    def e(t):
        if t < soft: return k * t * t / (2 * soft)
        if t > 1 - soft: return 1 - k * (1 - t) ** 2 / (2 * soft)
        return k * (t - soft / 2)
    cam.rotation_mode = "QUATERNION"; last = None
    for f in range(start, end + 1):
        t = e((f - start) / max(1, end - start)); t = (g ** t - 1) / (g - 1) if even else t; p, q = (Vector(a[i]).lerp(Vector(b[i]), t) for i in (0, 1)); cam.location = p; r = (q - p).to_track_quat("-Z", "Y")
        if last and last.dot(r) < 0: r.negate()
        last = r; cam.rotation_quaternion = r; cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_quaternion", frame=f)


def camera(at, aim, lens=50, fstop=None):
    c = bpy.data.objects.new("CamDocu", bpy.data.cameras.new("CamDocu")); S = bpy.context.scene; S.collection.objects.link(c); c.location = at; c.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); c.data.lens = lens; S.camera = c
    if fstop: c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fstop; c.data.dof.focus_distance = (Vector(aim) - Vector(at)).length
    return c


def cycles(w=1280, h=720, samples=96):
    S = bpy.context.scene; S.render.engine = "CYCLES"; p = bpy.context.preferences.addons["cycles"].preferences; C = S.cycles; C.device = "CPU"
    for t in ("OPTIX", "HIP", "METAL", "ONEAPI"):      # the first kind of card that is really there; none = the processor draws, slowly
        try: p.compute_device_type = t
        except TypeError: continue      # this system has no such kind
        p.get_devices(); D = [d for d in p.devices if d.type == t]
        if D: C.device = "GPU"; [setattr(d, "use", d.type == t) for d in p.devices]; break
    C.samples = samples; C.use_adaptive_sampling = True; C.adaptive_threshold = .02; C.use_denoising = True; C.max_bounces = 8; C.diffuse_bounces = 4; C.transparent_max_bounces = 16; C.sample_clamp_indirect = 4; C.caustics_reflective = C.caustics_refractive = False
    S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = w, h, 100; S.render.use_persistent_data = True; S.render.fps = 24


def quiet(night=(.009, .012, .014)):
    """The look of the film: a dark world outside, less colour in everything that is not the yellow thing."""
    world(night); V = bpy.context.scene.view_settings; V.view_transform = "AgX"; V.look = "AgX - Medium High Contrast"; mute(.45)

# Sky, window, fill, practical lamp. Powers are multiples of the room's own lights.
MOODS = {
    "night lamp": ((.012,.024,.054), (.63,(.30,.54,1)), (.70,(.52,.68,1)), (1.24,(1,.57,.27))),
    "cold morning": ((.74,.87,1), (2.4,(.66,.84,1)), (2.8,(.73,.86,1)), (.06,(1,.91,.77))),
    "blue night": ((.008,.026,.10), (1.15,(.15,.42,1)), (.94,(.20,.43,1)), (.26,(.48,.67,1))),
    "old archive": ((.35,.20,.10), (1.42,(1,.61,.29)), (1.35,(1,.70,.46)), (.88,(1,.63,.36))),
}


def mood(name):
    """Relight the existing lamps. Repeating a mood never compounds its strength."""
    import settings
    if name not in MOODS: raise settings.Missing("Choose " + ", ".join(MOODS))
    sky, window, fill, key = MOODS[name]
    world(sky)
    bpy.context.scene.view_settings.look = "AgX - Base Contrast" if name == "old archive" else "AgX - Medium High Contrast"
    for o in bpy.context.scene.objects:
        if o.type != "LIGHT": continue
        light = o.data
        n = o.name.lower()
        power, color = window if "window" in n or light.type == "SUN" else (
            fill if any(k in n for k in ("fill", "door", "hall", "soft", "passage")) else key)
        if "watts" not in light: light["watts"] = light.energy
        light.energy, light.color = light["watts"] * power, color
    for m in bpy.data.materials:
        if not m.node_tree: continue
        b = m.node_tree.nodes.get("Principled BSDF")
        if not b: continue
        if m.name.startswith(("bulb", "opal", "Lamp bulb", "desk_lamp_arm_01_light")):
            strength = b.inputs["Emission Strength"]
            if "glow" not in m: m["glow"] = strength.default_value
            strength.default_value = m["glow"] * (0 if name in ("cold morning", "blue night") else key[0])
        if m.name in ("Skyline", "City", "Distant"):
            b.inputs["Emission Color"].default_value = (*window[1], 1)
            b.inputs["Emission Strength"].default_value = {"City": .048, "Skyline": .23, "Distant": 1.8}[m.name] * window[0]


def shot(name):
    """Calm framing for the three rooms, over the current shot length."""
    import settings
    scene = bpy.context.scene
    if "DESK" in scene.objects:
        aim, at = (2.45,2.34,1.05), (3.17,.23,1.64)
        side, top = (1.38,1.15,1.35), (2.45,2.04,2.72)
        detail = (2.45,2.18,.75)
    elif "ARMCHAIR" in scene.objects:
        aim, at = (1.90,1.66,.86), (2.60,-1.47,1.45)
        side, top = (3.44,.32,1.14), (2.06,1.69,2.58)
        detail = (2.06,1.97,.47)
    else:
        aim, at = (1.66,1.63,.93), (1.20,-1.12,1.49)
        side, top = (.62,.54,1.055), (1.81,.38,2.28)
        detail = (1.78,1.48,.75)
    aim, at = Vector(aim), Vector(at)
    lens = 36
    if name in ("slow closer", "slow back"):
        end = at.lerp(aim, .15)
        if name == "slow back": at, end = end, at
    elif name == "sideways":
        at = Vector(side)
        right = (aim-at).cross(Vector((0,0,1))).normalized()
        end = at + right * .36
        at -= right * .14
        lens = 32
    elif name == "above":
        at, aim = Vector(top), Vector(detail)
        end = at.lerp(aim, .085)
        lens = 28
    else: raise settings.Missing("Choose slow closer, slow back, sideways or above.")
    cam = camera(at, aim, lens, 6.3)
    cam.data.dof.focus_distance = ((at+end)/2 - aim).length
    move(cam, (at, aim), (end, aim), scene.frame_start, scene.frame_end)
    scene.frame_set(scene.frame_start)
    return cam


def label(title, sub="", stand=(0,0,0), yaw=0, size=.12, start=1, end=16):
    """Fixed in metres at the first line's left baseline. Zero degrees faces south."""
    from mathutils import Matrix
    from settings import Missing
    if not title.strip() or size <= 0 or end <= start: raise Missing("Give a title, positive height and a fade ending after it starts.")
    r = Matrix.Translation(stand) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.pi/2, 4, "X")
    labels = []
    for line, height, y, color in [(title, size, 0, (1,.94,.79)), (sub, .58*size, -1.02*size, (1,.70,.25))]:
        if not line: continue
        c = bpy.data.curves.new("Title", "FONT")
        c.body, c.size, c.space_character = line, height/.70, 1.12
        c.extrude = .012*height
        o = bpy.data.objects.new("Title " + line, c)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = r @ Matrix.Translation((0,y,0))
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = o.visible_transmission = False
        o["letter"] = height
        m = bpy.data.materials.new("Title ink")
        m.use_nodes = True
        c.materials.append(m)
        tree = m.node_tree
        tree.nodes.clear()
        out, mix, clear, ink = [tree.nodes.new("ShaderNode"+k) for k in ("OutputMaterial","MixShader","BsdfTransparent","Emission")]
        ink.inputs[0].default_value = (*color,1)
        ink.inputs[1].default_value = 2.2
        tree.links.new(clear.outputs[0], mix.inputs[1])
        tree.links.new(ink.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], out.inputs[0])
        for frame, amount in ((start,0.), (end,1.)):
            mix.inputs[0].default_value = amount
            mix.inputs[0].keyframe_insert("default_value", frame=frame)
        labels.append(o)
    return labels


def readable(labels, cam, frames, small=.02):
    """Return framing, height and obstruction warnings at the requested frames."""
    from bpy_extras.object_utils import world_to_camera_view
    scene = bpy.context.scene
    now, bad = scene.frame_current, []
    try:
        for f in frames:
            scene.frame_set(f)
            eye = cam.matrix_world.translation
            for o in labels:
                corners = [o.matrix_world @ Vector(v) for v in o.bound_box]
                points = [world_to_camera_view(scene, cam, v) for v in corners]
                def warn(reason): bad.append((f, o.data.body, reason))
                if any(v.z <= 0 or not (.03 <= v.x <= .97 and .03 <= v.y <= .97) for v in points): warn("leaves the picture")
                if (o.matrix_world.col[2].xyz).dot(eye-o.matrix_world.translation) <= 0: warn("faces away")
                if min(abs(points[i].y-points[j].y) for i,j in [(0,3),(4,7)]) < small: warn("too small")
                for target in [*corners[::2], sum(corners, Vector())/8]:
                    ray = (target-eye).normalized()
                    a = eye
                    for _ in range(16):
                        hit, p, _, _, obj, _ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), a, ray, distance=max(0,(target-a).length-.005))
                        if not hit: break
                        if obj.visible_camera and not obj.hide_render and obj not in labels and not obj.name.startswith("pane"):
                            warn("hidden by " + obj.name)
                            break
                        a = p + ray*.001
                    if bad and bad[-1][:2] == (f, o.data.body): break
    finally:
        scene.frame_set(now)
    return bad
