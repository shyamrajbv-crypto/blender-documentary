"""polyhaven.py: loads free models and surfaces from polyhaven.com (all CC0: free for everything, also for money)."""
import difflib, hashlib, json, os, sys, time, urllib.error, urllib.request
import settings
API = "https://api.polyhaven.com"; KINDS = {"model": "models", "surface": "textures"}


def web(url):
    for i in range(4):      # a short failure of the net is no reason to give up; a page that is not there is
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "3d-documentary-starter-kit/1.0"}), timeout=120) as r: return r.read()
        except urllib.error.HTTPError: raise
        except OSError:
            if i == 3: raise
            time.sleep(2 * 3 ** i)


def fetch(url, path, md5):
    """One file, checked. First under another name: a broken download is never taken for a finished one."""
    if os.path.exists(path) and hashlib.md5(open(path, "rb").read()).hexdigest() == md5: return 0
    d = web(url)
    if hashlib.md5(d).hexdigest() != md5: sys.exit(f"{url} arrived damaged. Start again.")
    os.makedirs(os.path.dirname(path), exist_ok=True); open(part := f"{path}.{os.getpid()}.part", "wb").write(d); os.replace(part, path); return len(d)


def get(kind, name):
    """A model with its pictures in 1k, a surface in 2k (colour, bumps, roughness)."""
    if kind not in KINDS: sys.exit('get needs the word model or surface, then the name')
    try: F = json.loads(web(f"{API}/files/{name}"))
    except urllib.error.HTTPError as e:
        if e.code != 404: raise
        F = {}
    out = os.path.join(settings.MODELS if kind == "model" else settings.TEXTURES, name); q = []
    if kind == "model" and "gltf" in F:
        g = F["gltf"]["1k"]["gltf"]; q = [(g["url"], os.path.basename(g["url"]), g["md5"])] + [(v["url"], k, v["md5"]) for k, v in g["include"].items()]; q.append(q.pop(0))      # the .gltf last: when it is there, all is there
    if kind == "surface" and {"Diffuse", "coll1"} & set(F): q = [(f["url"], os.path.basename(f["url"]), f["md5"]) for m in ("nor_gl", "Rough", *(("Diffuse",) if "Diffuse" in F else ("coll1", "Displacement"))) if m in F for f in [F[m]["2k"]["jpg"]]]
    if not q: sys.exit(f'Poly Haven has no {kind} "{name}".' + (f' Did you mean {", ".join(m)}?' if (m := difflib.get_close_matches(name, json.loads(web(f"{API}/assets?t={KINDS[kind]}")), 3, .5)) else ""))
    for _, f, _ in q:
        if os.path.isabs(f) or ".." in f.replace("\\", "/").split("/"): sys.exit(f"{name}: strange file name {f}, nothing was loaded.")
    n = sum(fetch(u, os.path.join(out, f), m) for u, f, m in q); print(f"{kind} {name}: {len(q)} files, {n / 1e6:.1f} MB loaded, in {out}", flush=True)


def find(word):
    """Models whose name, group or words hold this word. Width, depth, height in metres: some are whole sets and wider than you think."""
    L = [(k, a) for k, a in json.loads(web(f"{API}/assets?t=models")).items() if word.lower() in " ".join([k, a["name"], *a.get("tags", []), *a.get("categories", [])]).lower()]
    for k, a in sorted(L)[:60]: print(k, "|", " x ".join(f"{v / 1000:.2f}" for v in a.get("dimensions") or []) or "size unknown")
    print(f"{len(L)} models")


def plan(P):
    """Everything a plan needs and that is not here yet."""
    name = lambda s: s if isinstance(s, str) else s[0] if isinstance(s, list) else None
    M = {t["model"] for t in P.get("things", []) if "model" in t}; T = {name(s) for r in P["rooms"].values() for k, s in r.items() if k in ("floor", "walls", "ceiling", "trim")} | {name(t.get(k)) for t in P.get("things", []) for k in ("body", "cloth")} | {name(o.get("trim")) for o in P.get("openings", [])}
    if any(t.get("make") == "table" and "body" not in t for t in P.get("things", [])): T.add("oak_veneer_02")
    for k in sorted(M): settings.model(k) or get("model", k)
    for k in sorted(T - {None}): settings.texture(k) or get("surface", k)
