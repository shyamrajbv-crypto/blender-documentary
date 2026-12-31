"""rooms.py: a furnished room from a plan (a JSON file), in metres.

A wall is not a box with a hole in it: the house is a grid of cells, solid or air, and only the faces between the two are built.
So walls have real thickness, corners close, and taking off a wall or the roof only means "these cells are air now".
What was taken off stays as a GHOST: the camera does not see it, light does. The room is still lit like a closed room.
Sides are N E S W (north = +Y, away from the camera). The front of a model looks to -Y, as Poly Haven makes them.
"""
import bpy, bmesh, glob, json, math, os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import settings

TURN = dict(S=0, E=90, N=180, W=-90)


def flat(name, color, rough=.6, metal=0., emit=0.):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit: b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = emit; b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    return m


def pbr(tex, size=2., tint=(1, 1, 1), rough=1.):
    """Poly Haven texture as material; size = metres one tile covers (our meshes carry UVs in metres)."""
    name = f"{tex}_{size}_{tint}"
    if name in bpy.data.materials: return bpy.data.materials[name]
    d = settings.texture(tex)
    if not d: raise settings.Missing(f"The surface {tex} is missing. python kit.py get surface {tex}")
    m = bpy.data.materials.new(name); m.use_nodes = True; T = m.node_tree; b = T.nodes["Principled BSDF"]
    uv = T.nodes.new("ShaderNodeTexCoord"); mp = T.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / size,) * 3
    T.links.new(uv.outputs["UV"], mp.inputs[0])
    def img(key, data=True):
        f = [p for p in glob.glob(d + "/*") if key in os.path.basename(p).lower()]
        if not f: return None
        n = T.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(f[0], check_existing=True)
        if data: n.image.colorspace_settings.name = "Non-Color"
        T.links.new(mp.outputs[0], n.inputs[0]); return n
    c = img("_diff", False); r = img("_rough"); n = img("_nor_gl")
    if c:
        x = T.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1; x.inputs[7].default_value = (*tint, 1)
        T.links.new(c.outputs[0], x.inputs[6]); T.links.new(x.outputs[2], b.inputs["Base Color"])
    if r:
        x = T.nodes.new("ShaderNodeMath"); x.operation = "MULTIPLY"; x.inputs[1].default_value = rough
        T.links.new(r.outputs[0], x.inputs[0]); T.links.new(x.outputs[0], b.inputs["Roughness"])
    if n:
        x = T.nodes.new("ShaderNodeNormalMap"); T.links.new(n.outputs[0], x.inputs["Color"]); T.links.new(x.outputs[0], b.inputs["Normal"])
    return m


def surface(s):
    """'texture id' | [id, tile metres, [r,g,b] tint] | {'color':[r,g,b],'rough':.5}"""
    if isinstance(s, str): return pbr(s)
    if isinstance(s, dict): return flat("flat_%s_%s_%s" % (s["color"], s.get("rough", .6), s.get("glows", 0)), s["color"], s.get("rough", .6), s.get("metal", 0), s.get("glows", 0))      # glows = strength of its own light: a flame
    return pbr(s[0], s[1] if len(s) > 1 else 2., tuple(s[2]) if len(s) > 2 else (1, 1, 1))


def section(color, light=.15):
    """The cut through a wall: broken stone in mortar, shining a little by itself (the ghost wall touches it, so no lamp can reach it)."""
    m = flat("section", color, emit=light); T = m.node_tree; b = T.nodes["Principled BSDF"]; N = T.nodes.new
    g, v, r = N("ShaderNodeNewGeometry"), N("ShaderNodeTexVoronoi"), N("ShaderNodeMapRange"); v.inputs["Scale"].default_value = 48; r.inputs[1].default_value = .1; r.inputs[2].default_value = .75; r.inputs[3].default_value = light * 1.15; r.inputs[4].default_value = light * .7
    T.links.new(g.outputs["Position"], v.inputs["Vector"]); T.links.new(v.outputs["Distance"], r.inputs[0]); T.links.new(r.outputs[0], b.inputs["Emission Strength"]); return m


def glass():
    """Pane glass: a mirror by angle over plain transparency. No refraction, so it throws no black shadow.
    The angle is worked out by hand (Schlick): the Fresnel node turns to full mirror on back faces and speckles thin panes black."""
    m = bpy.data.materials.get("pane")
    if m: return m
    m = bpy.data.materials.new("pane"); m.use_nodes = True; T = m.node_tree; T.nodes.clear(); N = T.nodes.new
    o, x, t, g = N("ShaderNodeOutputMaterial"), N("ShaderNodeMixShader"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeBsdfGlossy")
    G, d = N("ShaderNodeNewGeometry"), N("ShaderNodeVectorMath"); d.operation = "DOT_PRODUCT"; T.links.new(G.outputs["Normal"], d.inputs[0]); T.links.new(G.outputs["Incoming"], d.inputs[1]); f = d; out = "Value"
    for op, v in (("ABSOLUTE", 0), ("SUBTRACT", None), ("POWER", 5), ("MULTIPLY_ADD", .92)):
        m1 = N("ShaderNodeMath"); m1.operation = op; T.links.new(f.outputs[out], m1.inputs[1 if v is None else 0]); m1.inputs[0 if v is None else 1].default_value = 1 if v is None else v; f = m1; out = 0
    f.inputs[2].default_value = .04; g.inputs["Roughness"].default_value = .02; t.inputs[0].default_value = (.93, .96, .95, 1)
    T.links.new(f.outputs[0], x.inputs[0]); T.links.new(t.outputs[0], x.inputs[1]); T.links.new(g.outputs[0], x.inputs[2]); T.links.new(x.outputs[0], o.inputs[0])
    return m


def solid(name, xs, ys, zs, inside, mats, slot=lambda c, n: 0, col=None):
    """Closed mesh around every cell whose centre is inside(). slot(cell centre outside the face, normal axis+sign) picks the material."""
    ax = [sorted(set(round(v, 5) for v in a)) for a in (xs, ys, zs)]; n = [len(a) - 1 for a in ax]
    mid = [[(a[i] + a[i + 1]) / 2 for i in range(len(a) - 1)] for a in ax]
    S = np.zeros([k + 2 for k in n], bool)
    for i in range(n[0]):
        for j in range(n[1]):
            for k in range(n[2]): S[i + 1, j + 1, k + 1] = inside(mid[0][i], mid[1][j], mid[2][k])
    def m(a, i): return mid[a][i - 1] if 0 < i <= n[a] else (ax[a][0] - .01 if i <= 0 else ax[a][-1] + .01)
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); V = {}
    def vert(p):
        if p not in V: V[p] = bm.verts.new(p)
        return V[p]
    for i, j, k in np.argwhere(S):
        lo = [ax[0][i - 1], ax[1][j - 1], ax[2][k - 1]]; hi = [ax[0][i], ax[1][j], ax[2][k]]
        for a in range(3):
            for s in (0, 1):
                q = [i, j, k]; q[a] += 1 if s else -1
                if S[tuple(q)]: continue
                b, c = (a + 1) % 3, (a + 2) % 3; P = []
                for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)) if s else ((0, 0), (0, 1), (1, 1), (1, 0)):
                    p = [0] * 3; p[a] = (lo, hi)[s][a]; p[b] = (lo, hi)[u][b]; p[c] = (lo, hi)[v][c]; P.append(tuple(p))
                f = bm.faces.new([vert(p) for p in P]); f.material_index = slot((m(0, q[0]), m(1, q[1]), m(2, q[2])), (a, s))
                for l in f.loops: x, y, z = l.vert.co; l[uv].uv = ((x, y), (y, z), (x, z))[{2: 0, 0: 1, 1: 2}[a]]
    bmesh.ops.dissolve_limit(bm, angle_limit=.001, verts=bm.verts, edges=bm.edges, delimit={"MATERIAL"})
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for x in mats: me.materials.append(x)
    o = bpy.data.objects.new(name, me); (col or bpy.context.scene.collection).objects.link(o); return o


def box(name, lo, hi, mat, col=None, bevel=.003):
    o = solid(name, (lo[0], hi[0]), (lo[1], hi[1]), (lo[2], hi[2]), lambda *a: True, [mat], col=col)
    if bevel: b = o.modifiers.new("bevel", "BEVEL"); b.width = bevel; b.segments = 2
    return o


def shell(P, col):
    t = P.get("wall", .25); slab = P.get("slab", .25); roof = .2; rooms = P["rooms"]
    cut = [c.split(".") for c in P.get("cut", [])]
    rect = {k: r["rect"] for k, r in rooms.items()}; L0 = {k: r.get("level", 0) for k, r in rooms.items()}; H = {k: L0[k] + r.get("height", 2.7) for k, r in rooms.items()}      # floor and ceiling, from the zero point of the house
    over = lambda k, j: j != k and L0[j] >= H[k] and rect[j][0] < rect[k][2] and rect[k][0] < rect[j][2] and rect[j][1] < rect[k][3] and rect[k][1] < rect[j][3]      # j lies above k
    span = {k: (max((H[j] for j in rooms if over(j, k)), default=-99), min((L0[j] for j in rooms if over(k, j)), default=99)) for k in rooms}      # a wall that is taken off is taken off in its own storey only
    ops = []
    for o in P.get("openings", []):
        x0, y0, x1, y1 = rect[o["room"]]; a, w = o["at"], o["width"]; z0 = L0[o["room"]] + o.get("sill", 0.); z1 = z0 + o["height"]
        b = dict(E=(x1, y0 + a, x1 + t, y0 + a + w), W=(x0 - t, y0 + a, x0, y0 + a + w), N=(x0 + a, y1, x0 + a + w, y1 + t), S=(x0 + a, y0 - t, x0 + a + w, y0))[o["side"]]
        ops.append((*b, z0, z1, o))
    def room(x, y, z=.01): return next((k for k, (a, b, c, d) in rect.items() if a < x < c and b < y < d and L0[k] < z < H[k]), None)
    def opening(x, y, z): return next((o for o in ops if o[0] < x < o[2] and o[1] < y < o[3] and o[4] < z < o[5]), None)
    def offwall(x, y, z):   # is this cell in a wall that was taken off (floor slab under it goes too, so the section is one clean line)
        for k, s in cut:
            a, b, c, d = rect[k]
            if not span[k][0] < z < span[k][1]: continue
            if s == "S" and y < b and a - t < x < c + t or s == "N" and y > d and a - t < x < c + t or s == "W" and x < a and b - t < y < d + t or s == "E" and x > c and b - t < y < d + t: return True
        return False
    def full(x, y, z):      # solid before anything is taken off
        if room(x, y, z) or opening(x, y, z): return False
        return any(a - t < x < c + t and b - t < y < d + t and L0[k] - slab < z < H[k] + roof for k, (a, b, c, d) in rect.items())
    def keep(x, y, z):
        if not full(x, y, z) or offwall(x, y, z): return False
        return any(a - t < x < c + t and b - t < y < d + t and L0[k] - slab < z < H[k] + (0 if [k, "roof"] in cut else roof) for k, (a, b, c, d) in rect.items())
    xs, ys, zs = [], [], []
    for k, (a, b, c, d) in rect.items(): xs += [a - t, a, c, c + t]; ys += [b - t, b, d, d + t]; zs += [L0[k] - slab, L0[k], H[k], H[k] + roof]
    for o in ops: xs += [o[0], o[2]]; ys += [o[1], o[3]]; zs += [o[4], o[5]]
    names = list(rooms); q = P.get("section", (.62, .60, .56)); mats = [surface(q) if isinstance(q, dict) else section(q), flat("outside", (.10, .11, .115), .9)]
    for k in names: r = rooms[k]; mats += [surface(r["floor"]), surface(r["walls"]), surface(r.get("ceiling", {"color": [.6, .6, .58]}))]
    def slot(c, n):
        k = room(*c) or None
        if k: return 2 + 3 * names.index(k) + (1 if n[0] != 2 else 0 if n[1] else 2)
        o = opening(*c)
        if o: return 2 + 3 * names.index(o[6]["room"]) + (0 if n == (2, 1) else 1)
        return 0 if full(*c) else 1
    A = solid("shell", xs, ys, zs, keep, mats, slot, col)
    G = solid("ghost", xs, ys, zs, lambda *c: full(*c) and not keep(*c), [flat("ghost", (.5, .5, .5), .9)], col=col)
    G.visible_camera = G.visible_transmission = False
    # skirting boards and door frames use the same cells, so they stop exactly where the wall stops
    sk, fr = .018, .02; tr = []
    for k, (a, b, c, d) in rect.items():
        r = rooms[k]; h = r.get("skirting", .09)
        if h:
            def base(x, y, z, k=k, a=a, b=b, c=c, d=d):
                if room(x, y, L0[k] + .01) != k: return False
                for s, near, q in (("W", x < a + sk, (a - .01, y)), ("E", x > c - sk, (c + .01, y)), ("S", y < b + sk, (x, b - .01)), ("N", y > d - sk, (x, d + .01))):
                    if near and [k, s] not in cut and not opening(*q, L0[k] + .02): return True
                return False
            oo = [o for o in ops]; w = [v for o in oo for v in (o[0], o[2]) if a < v < c]; v2 = [v for o in oo for v in (o[1], o[3]) if b < v < d]
            tr.append(solid("skirting_" + k, [a, a + sk, c - sk, c] + w, [b, b + sk, d - sk, d] + v2, [L0[k], L0[k] + h], base, [surface(r.get("trim", {"color": [.35, .34, .32]}))], col=col))
    for i, (x0, y0, x1, y1, z0, z1, o) in enumerate(ops):
        if o.get("trim") == "none": continue      # two rooms that are one: no frame between them
        m = surface(o.get("trim", {"color": [.32, .31, .29], "rough": .45})); f = .07; sill = o.get("sill", 0.); lv = L0[o["room"]]; alongy = o["side"] in "EW"
        def ring(x, y, z):
            u = y if alongy else x; lo, hi = (y0, y1) if alongy else (x0, x1)
            return not (lo + .012 < u < hi - .012 and (z0 + (.012 if sill else -1)) < z < z1 - .012)
        A0, A1 = (y0, y1) if alongy else (x0, x1); D0, D1 = (x0, x1) if alongy else (y0, y1)
        g = [A0 - f, A0 + .012, A1 - .012, A1 + f]; dd = [D0 - fr, D1 + fr]; z = [z0 - (f if sill else 0), z0 + (.012 if sill else 0), z1 - .012, z1 + f]
        def fn(x, y, zz):   # lining inside the hole plus a flat frame on both faces of the wall
            u, v = (y, x) if alongy else (x, y); inhole = A0 < u < A1 and z0 < zz < z1
            return ring(x, y, zz) and (inhole or v < D0 or v > D1)
        g += [A0, A1]; dd += [D0, D1]; z += [z0, z1]
        tr.append(solid(f"frame_{i}", dd if alongy else g, g if alongy else dd, z, fn, [m], col=col))
        if o.get("kind") == "window":
            nb = o.get("bars", [2, 3]); W = A1 - A0; mid = (D0 + D1) / 2; b2 = .018; gu = [A0 + W * i / nb[0] for i in range(nb[0] + 1)]; gz = [z0 + (z1 - z0) * i / nb[1] for i in range(nb[1] + 1)]
            e = lambda q, L: any(abs(q - v) < b2 for v in L); U = [v + s for v in gu for s in (-b2, b2)]; Z = [v + s for v in gz for s in (-b2, b2)]; D = [mid - .02, mid + .02]
            tr.append(solid(f"bars_{i}", D if alongy else U, U if alongy else D, Z, lambda x, y, zz: e(y if alongy else x, gu) or e(zz, gz), [m], col=col))
            D = [mid - .003, mid + .003]; tr.append(solid(f"pane_{i}", D if alongy else [A0, A1], [A0, A1] if alongy else D, [z0, z1], lambda *a: True, [glass()], col=col))
        if o.get("kind") == "door" and ("open" in o or "id" in o):   # leaf hangs on the far end of the opening and swings into the named room
            L = A1 - A0 - .03; leaf = box(f"leaf_{i}", (0, -.02, .008), (L, .02, z1 - lv - .02), m, col)
            iron = flat("steel", (.5, .5, .5), .3, 1.)
            for s in (-1, 1):
                kn = box(f"handle_{i}{s}", (L - .10, min(.02 * s, .06 * s), 1.0), (L - .08, max(.02 * s, .06 * s), 1.02), iron, col); kn.parent = leaf
                kn = box(f"handleb_{i}{s}", (L - .20, min(.05 * s, .065 * s), 1.0), (L - .08, max(.05 * s, .065 * s), 1.02), iron, col); kn.parent = leaf
            q = math.radians(o.get("open", 0)); inn = dict(E=-1, W=1, N=-1, S=1)[o["side"]]; edge = D0 - .0 if inn < 0 else D1
            leaf.matrix_world = Matrix.Translation((edge + inn * .022, A1 - .015, lv) if alongy else (A1 - .015, edge + inn * .022, lv)) @ Matrix.Rotation(math.radians(-90 if alongy else 180) + (q if inn * (1 if alongy else -1) > 0 else -q), 4, "Z"); leaf["sense"] = 1 if inn * (1 if alongy else -1) > 0 else -1; leaf["open"] = float(o.get("open", 0)); leaf["door"] = o.get("id", ""); tr.append(leaf)
    return A, G, [o for o in tr if o.children or len(o.data.vertices)], room      # a room without a single wall has an empty skirting board, nobody can measure that


def _import(model, part, col, cache={}):
    key = (model, tuple(part or ()))
    if cache.get(key, "") in bpy.data.meshes: o = bpy.data.objects.new(model, bpy.data.meshes[cache[key]]); col.objects.link(o); return o
    f = settings.model(model)
    if not f: raise settings.Missing(f"The model {model} is missing. python kit.py get model {model}")
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f); new = [o for o in bpy.data.objects if o not in old]
    ms = [o for o in new if o.type == "MESH" and (not part or any(o.name.split(".")[0].endswith(p) for p in part))]
    if not ms: raise ValueError(f"{model}: no part {part}; it has {[o.name for o in new]}")
    for o in ms: w = o.matrix_world.copy(); o.animation_data_clear(); o.parent = None; o.matrix_world = w
    bpy.ops.object.select_all(action="DESELECT")
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(ms) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    for s in o.material_slots:
        if s.material and any(w in s.material.name for w in ("picture_frame", "clock")) and s.material.name.split(".")[0].endswith("_glass"): s.material = glass()      # its own glass is a black sheet, the picture behind it was never seen
    for x in new:
        try:
            if x != o: bpy.data.objects.remove(x)
        except ReferenceError: pass
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o)
    if part:   # a part keeps the place it had in the set: bring it to its own middle
        v = np.array([v.co for v in o.data.vertices]); lo, hi = v.min(0), v.max(0); o.data.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    cache[key] = o.data.name; return o


def _box(t, col): a, b, c = t["size"]; return [box("box", (-a / 2, -b / 2, 0), (a / 2, b / 2, c), surface(t.get("body", {"color": [.5, .5, .48]})), col, .004)]


def bounds(o):
    dg = bpy.context.evaluated_depsgraph_get(); lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for x in [o, *o.children_recursive]:
        if x.type != "MESH": continue
        e = x.evaluated_get(dg); v = np.empty(len(e.data.vertices) * 3, np.float32); e.data.vertices.foreach_get("co", v); v = np.c_[v.reshape(-1, 3), np.ones(len(v) // 3)] @ np.array(e.matrix_world).T
        lo, hi = np.minimum(lo, v[:, :3].min(0)), np.maximum(hi, v[:, :3].max(0))
    if lo[0] > hi[0]: raise ValueError(f'"{o.name}" has no surface, it cannot be measured')
    return lo, hi


def tree(o):
    dg = bpy.context.evaluated_depsgraph_get(); V, F = [], []
    for x in [o, *o.children_recursive]:
        if x.type != "MESH": continue
        e = x.evaluated_get(dg); n = len(V); V += [e.matrix_world @ v.co for v in e.data.vertices]; F += [[n + i for i in p.vertices] for p in e.data.polygons]
    return BVHTree.FromPolygons(V, F)


def make(plan):
    """Build the plan. Returns dict(things, shell, ghost, trim, rooms, problems). problems = things that cut into each other or hang in the air."""
    P = json.load(open(plan)) if isinstance(plan, str) else plan
    col = bpy.data.collections.new("rooms"); bpy.context.scene.collection.children.link(col)
    S, G, trim, _ = shell(P, col); T, prob, trees, LV = {}, [], {}, {"floor": 0}; up = lambda: bpy.context.view_layer.update()
    for i, t in enumerate(P.get("things", [])):
        name = t.get("id") or f'{t.get("model") or t["make"]}_{i}'; x0, y0, x1, y1 = P["rooms"][t["room"]]["rect"] if "room" in t else (0, 0, 0, 0); on = t.get("on", "floor"); LV[name] = lv = P["rooms"][t["room"]].get("level", 0) if "room" in t else LV.get(on, 0)      # storey
        if "make" in t:
            o = bpy.data.objects.new(name, None); col.objects.link(o)
            for c in MAKERS[t["make"]](t, col): c.parent = o
        else: o = _import(t["model"], t.get("part"), col)
        o.name = name; t.get("yellow") and yellow(o); o["thing"] = 1; [setattr(c, "visible_glossy", False) for c in (o, *o.children_recursive) if t.get("mirrored") is False]; side = t.get("against") or t.get("wall"); f = t.get("face", dict(N="S", S="N", E="W", W="E").get(side, "S"))
        turn = (TURN[f] if isinstance(f, str) else f) + t.get("turn", 0)
        o.matrix_world = Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Rotation(math.radians(t.get("tilt", 0)), 4, "X") @ Matrix.Scale(t.get("scale", 1), 4); up()
        lo, hi = bounds(o); c = (lo + hi) / 2; at = t.get("at", [0, 0])
        if side:
            g = t.get("gap", .001 if "wall" in t else .025); u = t["along"]
            x, y = dict(E=(x1 - g - hi[0], y0 + u - c[1]), W=(x0 + g - lo[0], y0 + u - c[1]), N=(x0 + u - c[0], y1 - g - hi[1]), S=(x0 + u - c[0], y0 + g - lo[1]))[side]
        elif on == "floor": x, y = x0 + at[0] - c[0], y0 + at[1] - c[1]
        else: a, b = bounds(T[on]); x, y = (a[0] + b[0]) / 2 + at[0] - c[0], (a[1] + b[1]) / 2 + at[1] - c[1]
        if "wall" in t: z = lv + t["z"] - c[2]
        elif on == "floor": z = lv + .0005 - lo[2]
        else:   # drop it: rays under its footprint find the surface it stands on
            if on not in trees: trees[on] = tree(T[on])
            top = lv + t.get("below", 99); hits = []
            for a in np.linspace(.12, .88, 6):
                for b in np.linspace(.12, .88, 6):
                    h = trees[on].ray_cast(Vector((x + lo[0] + (hi[0] - lo[0]) * a, y + lo[1] + (hi[1] - lo[1]) * b, top)), Vector((0, 0, -1)))[0]; hits.append(h.z if h else -9)
            hz = max(hits); z = hz + .0005 - lo[2]
            good = np.mean([hz - v < .006 for v in hits])
            a = np.sort([math.atan2(i // 6 - 2.5, i % 6 - 2.5) for i, v in enumerate(hits) if hz - v < .006]); round_ = max(*np.diff(a), a[0] + 2 * math.pi - a[-1]) < math.pi if len(a) > 2 else False      # a bread in a bowl, a lid on a pot: held on all sides
            if good < .45 and not round_: prob.append(f"{name}: only {good:.0%} of it stands on {on}")
        o.matrix_world = Matrix.Translation((x, y, z)) @ o.matrix_world
        if "hang" in t: o.matrix_world.translation = (x0 + t["hang"][0], y0 + t["hang"][1], lv + t["hang"][2])      # exactly there, for things over a table
        up(); T[name] = o
    # nothing may cut into anything
    ok = {tuple(sorted(p)) for p in P.get("touch", [])}
    for n, o in T.items(): trees[n] = tree(o)
    trees["shell"] = tree(S)
    for k in trim: trees[k.name] = tree(k)
    L = list(trees)
    for i, a in enumerate(L):
        for b in L[i + 1:]:
            if (a in T or b in T) and tuple(sorted((a, b))) not in ok and len(trees[a].overlap(trees[b])) > 0: prob.append(f"{a} cuts into {b}. " + " | ".join(f"{k} from {[round(float(v), 2) for v in p]} to {[round(float(v), 2) for v in q]}" for k in (a, b) if k in T for p, q in [bounds(T[k])]))
    return dict(things=T, shell=S, ghost=G, trim=trim, rooms=P["rooms"], problems=prob, plan=P)


def yellow(o):
    """The one thing the story is about. mute() in look.py leaves it alone."""
    m = flat("YELLOW", (1., .68, .05), .45); m["accent"] = 1
    for x in (o, *o.children_recursive):
        if x.type == "MESH": x.data.materials.clear(); x.data.materials.append(m)


MAKERS = {"box": _box}
