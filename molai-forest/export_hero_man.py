"""export_hero_man.py: exports ONLY the character (body, outfit, hair, shoes, armature) and all 12 baked Kimodo actions from free_man.blend to hero_man.glb.

Usage:
  blender -b 3d-documentary-starter-kit/free_man.blend --python-exit-code 1 -P molai-forest/export_hero_man.py -- molai-forest/assets/hero_man.glb
"""
import os, sys, bpy

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)

print("=== SOURCE OBJECTS IN free_man.blend ===")
for o in bpy.data.objects:
    print(f"  {o.type:8s} {o.name} | parent={o.parent.name if o.parent else None}")
print("=== ACTIONS IN free_man.blend ===")
for a in bpy.data.actions:
    print(f"  action: {a.name} | range={a.frame_range[:]} | slots={[s.name_display for s in a.slots]}")

# Keep ONLY character meshes (Man*, Sweater*, Pants*, hair, shoes) and their armature/root
KEEP_CLIPS = {"stand", "walk", "sit", "rise", "seated", "call", "drink", "read", "talk", "look", "write", "screen"}

# Find the armature
arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
if not arm:
    raise RuntimeError("No armature found in free_man.blend!")

# Deselect all, then select armature + all Man* meshes (exclude handheld prop meshes like cup/letter/telephone/pen/phone)
bpy.ops.object.select_all(action="DESELECT")
keep_objs = []
for o in bpy.data.objects:
    # Check for character body & clothing meshes (prefix "Man") or armature or root empty
    if o == arm or (o.type == "EMPTY" and o.name.startswith("MAN")) or (o.type == "MESH" and o.name.startswith("Man")):
        o.hide_viewport = False
        o.hide_render = False
        o.hide_set(False)
        o.select_set(True)
        keep_objs.append(o)

print("=== EXPORTING OBJECTS ===")
for o in keep_objs:
    print(f"  KEEP {o.type:8s} {o.name}")

# Ensure all 12 actions are pushed onto NLA tracks so glTF exporter includes every single one cleanly!
if not arm.animation_data:
    arm.animation_data_create()

# Clear existing NLA tracks to avoid duplicates
for tr in list(arm.animation_data.nla_tracks):
    arm.animation_data.nla_tracks.remove(tr)

for act in sorted(bpy.data.actions, key=lambda a: a.name):
    if act.name not in KEEP_CLIPS:
        continue
    act.use_fake_user = True
    tr = arm.animation_data.nla_tracks.new()
    tr.name = act.name
    st = tr.strips.new(act.name, int(act.frame_range[0]), act)
    if act.slots:
        st.action_slot = act.slots[0]
    tr.mute = False
    print(f"  NLA TRACK: {act.name} frames {act.frame_range[0]:.0f}..{act.frame_range[1]:.0f}")

# Clear active action so exporter reads all NLA tracks evenly without double-export
arm.animation_data.action = None
if arm.data:
    arm.data.pose_position = "POSE"

# Remove un-selected objects cleanly before export? No, use_selection=True keeps free_man.blend untouched!
bpy.context.view_layer.objects.active = arm

bpy.ops.export_scene.gltf(
    filepath=os.path.abspath(OUT),
    export_format="GLB",
    use_selection=True,
    export_apply=False,
    export_texcoords=True,
    export_normals=True,
    export_materials="EXPORT",
    export_image_format="AUTO",
    export_skins=True,
    export_yup=True,
    export_animations=True,
    export_animation_mode="NLA_TRACKS",
    export_nla_strips=True,
    export_nla_strips_merged_animation_name="Animation",
    export_force_sampling=True,
    export_frame_range=False,
    export_optimize_animation_size=True,
    export_lights=False,
    export_cameras=False,
)
sz = os.path.getsize(OUT) / (1024 * 1024)
print(f"EXPORTED {OUT} ({sz:.2f} MB)")
