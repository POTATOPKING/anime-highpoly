"""Build the independent Celeste example with Blender. No account, network or add-ons required."""
import argparse
from pathlib import Path
import json
import os
import subprocess

here = Path(__file__).resolve().parent
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("output",type=Path)
p.add_argument("--blender", default=os.environ.get("BLENDER_EXECUTABLE") or "blender")
p.add_argument("--draft",action="store_true",help="Render three small views and check the GLB")
p.add_argument("--check-only",action="store_true")
args = p.parse_args()
out = args.output.resolve()


def run(script, scene=None, *flags):
    subprocess.run([args.blender, "-b", "--factory-startup", "--disable-autoexec",
                    *([str(scene)] if scene else []), "--python-exit-code", "1", "-P",
                    str(here/script), "--", str(out), *flags], check=True)


scene = out/"Celeste.blend"
if not args.check_only:
    out.mkdir(parents=True, exist_ok=False)
    run("celeste.py")
    run("review.py", scene, *(["draft"] if args.draft else []))
    run("export_check.py", scene)

views = (["review","turn","back"] if args.draft else
         ["Full","Portrait","Crown","Profile"] + ["View_%03d"%a for a in range(0,360,45)])
for name in ["Celeste.blend","Celeste.glb","Locks.json"] + [v+".png" for v in views]:
    if (out/name).stat().st_size < 256:
        raise ValueError(name)
checks = json.loads((out/"mesh-check.json").read_text("utf8"))
if not checks["units_match"] or not checks["triangles_match"]:
    raise ValueError("Static GLB did not match saved scene")
print("OK",checks["reimport"])
