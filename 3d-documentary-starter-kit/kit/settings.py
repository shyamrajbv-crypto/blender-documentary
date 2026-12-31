"""settings.py: where things are. Only the standard library, because it runs inside Blender and outside."""
import glob, os, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/") + "/"
MODELS, TEXTURES, PICTURES = ROOT + "polyhaven/models", ROOT + "polyhaven/textures", ROOT + "pictures"


class Missing(Exception): pass      # something is not there: the message says what to do


def model(k):
    """-> the .gltf of a Poly Haven model, or None"""
    return next(iter(glob.glob(f"{MODELS}/{glob.escape(k)}/*.gltf")), None)


def texture(k):
    """-> the folder of a Poly Haven surface, or None"""
    return f"{TEXTURES}/{k}" if os.path.isdir(f"{TEXTURES}/{k}") else None


def blender():
    """The newest Blender on this computer. The variable BLENDER (path of the program) wins."""
    if os.environ.get("BLENDER"): return os.environ["BLENDER"]
    number = lambda p: [int(n) for n in os.path.basename(os.path.dirname(p)).split()[-1].split(".") if n.isdigit()]
    L = sorted(glob.glob(os.environ.get("ProgramFiles", "C:/Program Files") + "/Blender Foundation/Blender */blender.exe"), key=number) or glob.glob("/Applications/Blender*.app/Contents/MacOS/Blender")
    p = L[-1] if L else shutil.which("blender")
    if not p: sys.exit("Blender was not found. Install Blender 5.2 or newer from blender.org. If it is installed somewhere else, put the path of the program into the variable BLENDER.")
    return p
