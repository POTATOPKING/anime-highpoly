"""Unpack the shared neutral head and generate editable templates with local Blender."""
import argparse
import hashlib
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import json

ROOT = Path(__file__).resolve().parent.parent
HEAD = ROOT / "assets/head/HeadMaster.blend"
FAMILY = HEAD.parent / "family"
FORM = ROOT / "assets/body/Atelier.blend"
SHA = "5add6830aadfe49e486656deb89a87162b1d520b5632e4542c02b7a187803f42"


def restore():
    if HEAD.is_file():
        if hashlib.sha256(HEAD.read_bytes()).hexdigest() != SHA:
            raise ValueError("Different HeadMaster.blend found. Keep it and prepare a fresh copy of the kit.")
        return
    data = lzma.decompress(HEAD.with_suffix(".blend.xz").read_bytes())
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Unexpected head archive. Download a clean copy.")
    with HEAD.open("xb") as f:
        f.write(data)
    print("Restored", HEAD, flush=True)


def build(blender, job, dest, *args):
    if dest.exists():
        print("Keeping existing", dest, flush=True)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        result = Path(temp) / dest.name
        subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec",
                        "--python-exit-code", "1", "-P", str(ROOT / "scripts" / job),
                        "--", *args, str(result)], check=True)
        with result.open("rb") as src, dest.open("xb") as dst:
            shutil.copyfileobj(src, dst)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--blender", default=os.environ.get("BLENDER_EXECUTABLE") or "blender")
    ids = [q["id"] for q in json.loads((FAMILY / "profiles.json").read_text("utf-8"))]
    if any(not i.isascii() or not i.replace("_", "").isalnum() for i in ids):
        p.error("Bad profile id")
    p.add_argument("--only", choices=["all", "base", "body", *ids], default="all")
    opt = p.parse_args()
    if opt.only != "base" and not shutil.which(opt.blender):
        p.error("Pass --blender with the path to your Blender executable")
    if opt.only != "body":
        restore()
    for name in ids:
        if opt.only in ("all", name):
            build(opt.blender, "head/family.py", FAMILY / (name + ".blend"), name)
    if opt.only in ("all", "body"):
        build(opt.blender, "body/master.py", FORM)


if __name__ == "__main__":
    main()
