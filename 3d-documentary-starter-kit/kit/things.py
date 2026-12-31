"""things.py: small things that are made from numbers: {"make": "table"}, plate, soup plate, glass, pot, bowl, bread, pendant (a hanging lamp).
Write your own the same way: a function gets the words of the thing (t) and a collection, returns meshes round the origin (floor at 0, front = -Y) and goes into MAKE."""
import bpy, bmesh, math
import rooms
from rooms import box, flat, surface

ENAMEL = {"color": [.62, .62, .59], "rough": .35}; OAK = ["oak_veneer_02", .9, [.62, .50, .40]]


ENAMEL = {"color": [.62, .62, .59], "rough": .35}; OAK = ["oak_veneer_02", .9, [.62, .50, .40]]


def body(t, default): return surface(t.get("body", default))


def mesh(name, bm, mat, col, smooth=True):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = smooth; a = max(range(3), key=lambda i: abs(f.normal[i]))
        for l in f.loops: l[uv].uv = [c for i, c in enumerate(l.vert.co) if i != a]
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat); o = bpy.data.objects.new(name, me); col.objects.link(o); return o


def tube(name, points, r, mat, col, sides=12):
    """A bent pipe through points."""
    c = bpy.data.curves.new(name, "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = sides // 4; c.use_fill_caps = True; s = c.splines.new("POLY"); s.points.add(len(points) - 1)
    for q, p in zip(s.points, points): q.co = (*p, 1)
    o = bpy.data.objects.new(name, c); col.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); me.materials.clear(); me.materials.append(mat); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new(name, me); col.objects.link(o); return o


SHAPES = {
 "plate": ([(0, 0), (.075, 0), (.082, .006), (.122, .022), (.125, .025), (.121, .026), (.080, .011), (0, .009)], ENAMEL),
 "soup plate": ([(0, 0), (.065, 0), (.090, .030), (.121, .038), (.123, .041), (.119, .042), (.086, .035), (.062, .008), (0, .006)], ENAMEL),
 "glass": ([(0, 0), (.029, 0), (.031, .004), (.035, .100), (.034, .101), (.033, .100), (.028, .010), (0, .009)], None),
 "pot": ([(0, 0), (.112, 0), (.120, .008), (.120, .130), (.125, .133), (.120, .136), (.060, .152), (.014, .156), (.012, .166), (.022, .176), (.014, .186), (0, .187)], ENAMEL),
 "bowl": ([(0, 0), (.045, 0), (.050, .006), (.100, .060), (.112, .085), (.108, .086), (.094, .060), (.044, .012), (0, .010)], ENAMEL),
 "bread": ([(0, 0), (.030, 0), (.046, .010), (.050, .026), (.040, .044), (.020, .053), (0, .055)], {"color": [.34, .22, .12], "rough": .85}),
}


def turned(t, col):
    """Everything round: plate, soup plate, glass, pot, bowl, bread; or "outline": [[radius, height], ...] of your own."""
    P, mat = SHAPES.get(t["make"], (None, ENAMEL)); P = t.get("outline", P); bm = bmesh.new(); n = 48; rings = []
    for r, z in P: rings.append([bm.verts.new((0, 0, z))] if r < 1e-5 else [bm.verts.new((r * math.cos(i * math.tau / n), r * math.sin(i * math.tau / n), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n; q = [a[0], b[j], b[i]] if len(a) == 1 else [a[i], a[j], b[0]] if len(b) == 1 else [a[i], a[j], b[j], b[i]]; bm.faces.new(q)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return [mesh(t["make"], bm, rooms.glass() if mat is None and "body" not in t else body(t, mat or ENAMEL), col)]


def pendant(t, col):
    """Lamp over a table: enamel shade, bulb that is seen, cord up to the ceiling. "cord" = metres, "glow" = how bright the bulb looks, 0 = off."""
    m = body(t, {"color": [.10, .16, .13], "rough": .35}); h = .19; bm = bmesh.new(); n = 48; P = [(.030, h), (.045, h - .015), (.10, h - .065), (.19, .012), (.195, 0), (.188, .004), (.095, h - .075), (.028, h - .02)]; R = [[bm.verts.new((r * math.cos(i * math.tau / n), r * math.sin(i * math.tau / n), z)) for i in range(n)] for r, z in P]
    [bm.faces.new([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]) for a, b in zip(R, [*R[1:], R[0]]) for i in range(n)]; bmesh.ops.recalc_face_normals(bm, faces=bm.faces); g = bmesh.new(); bmesh.ops.create_uvsphere(g, u_segments=20, v_segments=12, radius=.032); [setattr(v.co, "z", v.co.z + .07) for v in g.verts]
    g_ = t.get("glow", 6.); b = flat(f"bulb {g_}", (1, .80, .55), emit=g_); b["accent"] = 1; return [mesh("shade", bm, m, col), mesh("bulb", g, b, col), tube("cord", [(0, 0, h - .02), (0, 0, h + t.get("cord", 1.))], .004, flat("black", (.01, .01, .01), .8), col)]


def table(t, col):
    """Dining table with four legs. size = length, width, height. "cloth": colour of a table cloth that hangs over the edge."""
    w, d, h = t.get("size", [1.3, .8, .75]); m = body(t, OAK); c = t.get("cloth"); h -= .004 if c else 0; O = [box("top", (-w / 2, -d / 2, h - .028), (w / 2, d / 2, h), m, col, .004)] + [box("apron", a, b, m, col) for a, b in (((-w / 2 + .09, -d / 2 + .10, h - .085), (w / 2 - .09, -d / 2 + .12, h - .028)), ((-w / 2 + .09, d / 2 - .12, h - .085), (w / 2 - .09, d / 2 - .10, h - .028)))] + [box("leg", (x - .028, y - .028, 0), (x + .028, y + .028, h - .028), m, col) for x in (-w / 2 + .065, w / 2 - .065) for y in (-d / 2 + .065, d / 2 - .065)]
    if c:      # flat on top, then down with soft waves
        bm = bmesh.new(); n = 60; R = []; e = .004; per = [(-w / 2 + w * i / n, -d / 2) for i in range(n)] + [(w / 2, -d / 2 + d * i / n) for i in range(n)] + [(w / 2 - w * i / n, d / 2) for i in range(n)] + [(-w / 2, d / 2 - d * i / n) for i in range(n)]
        for k, (out, z) in enumerate(((-.03, 0), (e, 0), (e + .006, -.012), (.010, -.04), (.016, -.065), (.020, -.085))):
            r = []
            for i, (x, y) in enumerate(per):
                if not k: r.append(bm.verts.new((x * (1 + 2 * out / w), y * (1 + 2 * out / d), h + .004))); continue      # inner ring: drawn smaller, not moved in: moved in it crossed itself at the corners and the whole top went black in real light
                u = out + max(0, k - 2) * .0035 * (1 + math.sin(i * .55 + 2 * math.sin(i * .13))); r.append(bm.verts.new((x + math.copysign(u, x) * (abs(x) > w / 2 - 1e-6), y + math.copysign(u, y) * (abs(y) > d / 2 - 1e-6), h + .004 + z)))
            R.append(r)
        [bm.faces.new([a[i], b[i], b[(i + 1) % len(a)], a[(i + 1) % len(a)]]) for a, b in zip(R, R[1:]) for i in range(len(a))]; bm.faces.new(R[0]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); O.append(mesh("cloth", bm, surface(c), col))
    return O


MAKE = {"table": table, "pendant": pendant, "round": turned, **{k: turned for k in SHAPES}}
rooms.MAKERS.update(MAKE)
