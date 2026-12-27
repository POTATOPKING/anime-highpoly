"""Blender background review of a saved character. Never grants a stage transition."""
import argparse
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "character3d"
sys.dont_write_bytecode = True
sys.path[:0] = [str(VENDOR), str(ROOT)]
import character_audit as audit
import character_versions as versions
from ref_png import VIEWS, pixels, png, require
from fnmatch import fnmatchcase

GEOMETRY = {"MESH", "CURVE", "SURFACE", "FONT", "META", "CURVES"}


def cli():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="op", required=True)
    for op in ("inspect", "uv", "views", "segments", "compare", "patch", "deform", "garment", "transfer", "glb"):
        s = sub.add_parser(op)
        s.add_argument("out", type=Path, help="New output directory")
        if op in ("inspect", "uv", "views"):
            s.add_argument("--frame", type=int)
        if op in ("inspect", "uv"):
            s.add_argument("--only", nargs="+", default=[])
        if op == "inspect":
            s.add_argument("--clearance-to")
        if op == "segments":
            s.add_argument("--report", type=Path, required=True)
            s.add_argument("--pairs", type=Path, required=True)
        if op == "uv":
            s.add_argument("--tiles", nargs="+", type=int, default=[1001])
            s.add_argument("--stretch", type=float, default=5.)
        if op == "views":
            group = s.add_mutually_exclusive_group()
            group.add_argument("--guide", type=Path, help="guide_scene.py guide-check.json")
            group.add_argument("--orbit", nargs=4, type=float, metavar=("X", "Y", "Z", "SPAN"))
            group.add_argument("--camera", help="Saved scene camera, default active")
            s.add_argument("--plates", type=Path, help="Independent Expected.png and Ink.png")
            s.add_argument("--center", type=float, nargs=3)
            s.add_argument("--angles", type=float, nargs="+")
            s.add_argument("--size", type=int, nargs=2, metavar=("W", "H"))
            s.add_argument("--hide", nargs="+", default=[])
            s.add_argument("--pixel", nargs=3, action="append", default=[], metavar=("VIEW", "X", "Y"))
            s.add_argument("--render", choices=["color", "layers", "alpha", "checker"])
            s.add_argument("--samples", type=int)
        if op in ("compare", "patch", "garment", "transfer"):
            s.add_argument("--protect", nargs="+", default=[])
            s.add_argument("--expect", required=op != "compare", help="SHA256 of the approved source file")
        if op == "compare":
            s.add_argument("--against", type=Path, required=True)
        if op == "patch":
            s.add_argument("--script", type=Path, required=True)
            s.add_argument("--include", nargs="+", type=Path, default=[])
            s.add_argument("--ref", nargs="+", type=Path, default=[])
        if op == "deform":
            s.add_argument("--recipe", type=Path, required=True)
            s.add_argument("--baseline", type=Path)
        if op == "garment":
            s.add_argument("--reference", type=Path, required=True)
            s.add_argument("--body", required=True)
            s.add_argument("--garment", required=True)
            s.add_argument("--max-gap", type=float, required=True)
            s.add_argument("--weights", action="store_true")
        if op == "transfer":
            s.add_argument("--donor", type=Path, required=True)
            s.add_argument("--object", required=True)
            s.add_argument("--donor-object")
            s.add_argument("--keys", nargs="+", required=True)
        if op == "glb":
            s.add_argument("--file", type=Path, required=True)
    return p.parse_args(sys.argv[sys.argv.index("--")+1:])


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def blend(p):
    p = p.resolve(strict=True)
    require(p.is_file() and p.suffix.lower() == ".blend", "Expected a saved .blend")
    return p


def setup_views(s, a, result):
    r = s.render
    require(not r.use_border and not r.use_multiview, "Disable crop and multiview on a review copy")
    require(len(s.view_layers) == 1, "Use a review copy with one view layer")
    require(not a.samples or a.samples > 0, "Invalid sample count")
    require(a.samples is None or (a.render == "color" and r.engine == "CYCLES" and a.samples > 0),
            "--samples requires --render color and Cycles")
    require(bool(a.guide) == bool(a.plates), "Use --guide and --plates together")
    require(a.center is None or a.guide, "--center is only for a translated guide")
    require(not a.angles or a.orbit, "--angles is only for --orbit")
    require(not a.size or not a.guide, "Use the original resolution of the guide")
    require(not a.size or a.orbit or a.size[0]*r.resolution_y == a.size[1]*r.resolution_x,
            "Preserve the aspect ratio of the saved camera")
    for pat in a.hide:
        group = [o for o in s.objects if fnmatchcase(o.name, pat) and o.type in GEOMETRY]
        require(group, "No matching geometry: "+pat)
        for obj in group:
            obj.hide_render = True
    result["hidden_patterns"] = a.hide
    result["viewport_render_mismatch"] = [
        ob.name for ob in s.objects if ob.type in GEOMETRY and not ob.hide_render
        and (not ob.visible_get() or any(m.show_viewport != m.show_render or
             (m.type == "SUBSURF" and m.levels != m.render_levels) for m in ob.modifiers))]
    result["native_hair_not_projected"] = [o.name for o in s.objects if o.type == "CURVES" and not o.hide_render]
    targets = {}
    if a.guide:
        g = read(a.guide)
        pair = g["target_pair"]
        require(pair["views"] == list(VIEWS) and pair["angles"] == [0,90,180], "Guide order mismatch")
        w,h = g["panels"]["Ink_Front"]
        for kind, key in (("Expected","source"), ("Ink","ink")):
            path = a.plates/(kind+".png")
            require(versions.file_hash(path) == g["sha256"][kind] == pair[key], "Stale plate: "+kind)
            raw = pixels(path)
            require(raw.shape == (h,3*w,4) and all(g["panels"][kind+"_"+n] == [w,h] for n in VIEWS),
                    "Panel dimensions changed")
        require(pair["source"] != pair["ink"], "Do not duplicate Expected and Ink")
        for j,name in enumerate(VIEWS):
            region = raw[:,j*w:(j+1)*w,:]
            ink = (1. - region[:,:,:3].mean(axis=2))*region[:,:,3]
            require(np.isfinite(ink).all() and np.ptp(ink)>.05 and ink.mean()<.5, "Check ink polarity: "+name)
            targets[name] = np.clip(ink,0,1)
        result["guide"] = dict(path=str(a.guide.resolve()), sha256=versions.file_hash(a.guide),
                               plates=str(a.plates.resolve()), pair=pair)
        center, span = a.center or g["center"], g["span"]
        shots = list(zip(VIEWS, pair["angles"]))
    elif a.orbit:
        w,h = a.size or (768,768)
        center, span = a.orbit[:3],a.orbit[3]
        shots = [(dict(zip([0,90,180],VIEWS)).get(t, f"Yaw{t:g}"),t) for t in a.angles or [0,90,180]]
        require(len({k for k,t in shots}) == len(shots) and all(math.isfinite(t) for _,t in shots),
                "Invalid or duplicate angles")
    else:
        if a.camera:
            s.camera = s.objects.get(a.camera)
        require(s.camera and s.camera.type=="CAMERA" and s.camera.data.type in ("ORTHO","PERSP"),
                "Select a camera or provide --orbit")
        pct = r.resolution_percentage
        w,h = a.size or (r.resolution_x*pct//100, r.resolution_y*pct//100)
        shots = [("Camera",None)]
    require(min(w,h)>=4, "Invalid resolution")
    r.resolution_x,r.resolution_y,r.resolution_percentage = w,h,100
    if a.guide or a.orbit:
        require(all(math.isfinite(x) for x in (*center,span)) and span>0, "Invalid framing")
        r.pixel_aspect_x = r.pixel_aspect_y = 1
        cam = bpy.data.objects.new("Check ortho",bpy.data.cameras.new("Check ortho"))
        s.collection.objects.link(cam)
        s.camera = cam
        cam.data.type,cam.data.ortho_scale = "ORTHO", span
        cam.data.clip_start,cam.data.clip_end = .001*span,8*span
        result.update(center=list(center), span=span)
    result["size"] = [w,h]
    result["pixel_aspect"] = [r.pixel_aspect_x,r.pixel_aspect_y]
    require(all(view in dict(shots) and 0<=int(x)<w and 0<=int(y)<h for view,x,y in a.pixel),
            "Pixel must name an output view and fall inside the frame")
    if a.render:
        # Geometry alignment must not depend on the sequencer, compositor or camera motion.
        r.use_compositing = r.use_sequencer = r.use_motion_blur = False
        r.use_file_extension = True
        r.image_settings.file_format = "PNG"
        r.image_settings.color_mode, r.image_settings.color_depth = "RGBA","8"
        if a.render != "color":
            from character_materials import override
            result["material_diagnostic"] = override(s,a.render,GEOMETRY)
        elif a.samples:
            s.cycles.samples = a.samples
    return shots,targets


def red_blue(target, actual):
    # Red target, cyan geometry, black overlap.
    return np.stack((1-actual, (1-target)*(1-actual*.36),1-target),axis=2) * (1-np.minimum(target,actual)[:,:,None])


def segments(a,result):
    """Render explicitly matched visible segments. Do not infer semantic IDs."""
    from contour_pairs import measure
    report = read(a.report)
    require(report.get("completed") and report.get("op")=="views" and "guide" in report,
            "Provide a completed --guide views report")
    require(result["sha256"]==report["sha256"], "The saved model differs from the views report")
    g = report["guide"]
    require(versions.file_hash(g["path"])==g["sha256"], "Changed calibration")
    for name,key in (("Expected","source"),("Ink","ink")):
        require(versions.file_hash(Path(g["plates"])/(name+".png"))==g["pair"][key], "Changed plate: "+name)
    for row in report["views"].values():
        require(versions.file_hash(a.report.parent/row["projection"])==row["sha256"], "Changed projection")
    w,h = report["size"]
    pairs = read(a.pairs)
    for pair in pairs:
        require(pair["view"] in VIEWS, "Name the single panel Front, Side or Back")
        for field in ("target","observed"):
            for x,y in pair[field]:
                require(0<=x<w and 0<=y<h,"Coordinates must be inside the original panel")
    stats = measure(pairs)
    result.update(measurements=stats,views_report=str(a.report.resolve()),guide=g,frame=report["frame"],
                  pairs_sha256=versions.file_hash(a.pairs),views_sha256=versions.file_hash(a.report),
                  scope="Reviewed correspondences supplied by caller. No semantic matching or approval.")
    shutil.copyfile(a.pairs,a.out/"pairs.json")
    for i,(pair,stat) in enumerate(zip(pairs,stats["segments"]),1):
        if not pair["target"] and not pair["observed"]:
            continue
        # Local panels retain their source pixel origin for small features.
        xy = np.array(pair["target"]+pair["observed"],dtype=float)
        x0,y0 = np.maximum(np.floor(xy.min(axis=0)).astype(int)-12,0)
        x1,y1 = np.minimum(np.ceil(xy.max(axis=0)).astype(int)+13,[w,h])
        def stroke(path):
            buf = np.zeros((y1-y0,x1-x0),np.float32)
            if not path:
                return buf
            pts = np.asarray(path,dtype=float) - [x0,y0]
            for left,right in zip(pts,pts[1:] if len(pts)>1 else pts):
                count = 1+int(math.ceil(np.linalg.norm(right-left)*4))
                for samples in np.array_split(np.linspace(left,right,count),1+count//4096):
                    x,y = samples.T
                    for dx in (0,1):
                        for dy in (0,1):
                            ix,iy = np.floor(x).astype(int)+dx, np.floor(y).astype(int)+dy
                            ok = (ix<buf.shape[1]) & (iy<buf.shape[0])
                            coverage = np.clip(1.28-np.hypot(ix-x,iy-y),0,1)
                            np.maximum.at(buf,(iy[ok],ix[ok]),coverage[ok])
            return buf
        dest = a.out/f"{i:04d}-{pair['view']}.png"
        png(dest,red_blue(stroke(pair["target"]),stroke(pair["observed"])))
        stat.update(overlay=dest.name, crop_xyxy=[int(v) for v in (x0,y0,x1,y1)])


def views(s,a,result):
    import visible_lines, character_probe
    shots, targets = setup_views(s,a,result)
    result["scope"] = "Viewport geometry, not composited alpha. Verify camera, occlusions and identity visually."
    result["views"] = {}
    result["render"] = a.render
    for name, angle in shots:
        cam = s.camera
        if angle is not None:
            t = math.radians(angle)
            axis = Vector((math.sin(t),-math.cos(t),0))
            cam.location = Vector(result["center"]) + 3*result["span"]*axis
            cam.rotation_euler = (-axis).to_track_quat("-Z","Y").to_euler()
        bpy.context.view_layer.update()
        line = a.out/(name+".projection.png")
        visible_lines.project(s,str(line),GEOMETRY)
        _, active, frame, persp, w, h = visible_lines.view(s)
        row = dict(projection=line.name, sha256=versions.file_hash(line), camera=cam.name,
                   world=[list(v) for v in active.matrix_world], frame=frame.tolist(),
                   perspective=bool(persp), angle=angle, probes=[])
        result["views"][name] = row
        for view,x,y in a.pixel:
            if name == view:
                row["probes"].append(character_probe.probe(s,(int(x),int(y)),GEOMETRY))
        if name in targets:
            target = targets[name]
            actual = 1.-pixels(line)[:,:,0]
            path = a.out/(name+".overlay.png")
            png(path,red_blue(target,actual))
            row["overlay"] = path.name
        if a.render:
            path = a.out/(name+"."+a.render+".png")
            s.render.filepath = str(path)
            require("FINISHED" in bpy.ops.render.render(write_still=True) and path.exists(), "Render failed")
            row["preview"] = path.name

def revision(src, a, result):
    from character_versions import revision as run
    bpy.context.preferences.filepaths.file_preview_type = "NONE"
    cfg = dict(blend=str(src),source_hash=result["sha256"],protect=a.protect,
               version="candidate",command={"garment":"garment-fit","transfer":"shape-transfer"}.get(a.op,a.op))
    if a.op == "compare":
        cfg["against"] = str(blend(a.against))
    elif a.op == "patch":
        # Only dedicated, trusted patch modules enter the project and embedded history.
        for path in [a.script,*a.include]:
            path = path.resolve(strict=True)
            dest = a.out/path.name
            require(path.suffix==".py" and not dest.exists() and not (VENDOR/path.name).exists(),
                    "Use unique .py files that do not shadow review tools")
            shutil.copyfile(path,dest)
        cfg.update(script=a.script.name,ref=[str(f.resolve(strict=True)) for f in a.ref])
    elif a.op == "garment":
        require(blend(a.reference)!=src, "Use a separate reference .blend with the original body")
        cfg.update(reference=str(blend(a.reference)),body=a.body,garment=a.garment,
                   max_gap=a.max_gap,weights=a.weights,ref=[str(blend(a.reference))])
    elif a.op == "transfer":
        require(blend(a.donor)!=src, "Use a separate donor .blend for shape transfer")
        cfg.update(object=a.object,donor=str(blend(a.donor)),donor_object=a.donor_object,
                   keys=a.keys,replace=False,ref=[str(blend(a.donor))])
    result["protect"] = a.protect
    result["revision"] = run(src,a.out,cfg)
    require(not result["revision"]["diff"]["violations"], "Protected objects changed. See report.json")


def check_glb(path,result):
    import struct
    require(path.suffix.lower()==".glb" and not bpy.data.filepath, "Start empty and provide a GLB")
    with path.open("rb") as f:
        magic, version, size, n, kind = struct.unpack("<4s4I",f.read(20))
        require(magic==b"glTF" and version==2 and size==path.stat().st_size and kind==0x4e4f534a
                and n<=size-20, "Bad GLB header")
        doc = json.loads(f.read(n))
    require(all("uri" not in row or row["uri"].startswith("data:")
                for k in ("buffers","images") for row in doc.get(k,[])), "Use a self-contained GLB")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # The importer otherwise creates an extra icosphere for custom bone shapes.
    require("FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True), "GLB import failed")
    scene = bpy.context.scene
    meshes = [ob for ob in scene.objects if ob.type=="MESH"]
    require(meshes,"No meshes after import")
    result["glb"] = dict(declared={k:len(doc.get(k,[])) for k in ("meshes","skins","animations","materials","images")},
        triangles=sum(len(m.data.loop_triangles) for m in meshes),
        meshes=[dict(name=m.name,uv=len(m.data.uv_layers),armature=getattr(m.find_armature(),"name",None),
                     shapes=[k.name for k in m.data.shape_keys.key_blocks][1:] if m.data.shape_keys else [])
                for m in meshes],
        armatures={o.name:len(o.data.bones) for o in scene.objects if o.type=="ARMATURE"},
        actions={act.name:list(act.frame_range) for act in bpy.data.actions},
        missing_images=[im.name for im in bpy.data.images if im.source=="FILE" and not im.has_data and not im.packed_file],
        scope="Blender import only. Check runtime playback, mapping, materials and budgets separately.")


def main(a, result):
    require(bpy.app.background,"Background mode only")
    if a.op=="glb":
        src=a.file.resolve(strict=True)
    else:
        require(bpy.data.filepath,"Load the saved .blend before -P")
        src=blend(Path(bpy.data.filepath))
    result.update(source=str(src),sha256=versions.file_hash(src),op=a.op,blender=bpy.app.version_string,
                  upstream=read(VENDOR/"ORIGIN.json")["revision"],review_required=True)
    if getattr(a,"expect",None):
        require(result["sha256"]==a.expect.lower(),"Source changed. Inspect the saved version again.")
    s = bpy.context.scene
    if getattr(a,"frame",None) is not None:
        s.frame_set(a.frame)
    bpy.context.view_layer.update()
    if a.op!="glb":
        result.update(scene=s.name,frame=s.frame_current,units=s.unit_settings.system,
                      meters_per_unit=s.unit_settings.scale_length)
    if a.op in ("inspect","uv"):
        opts = dict(command="inspect" if a.op=="inspect" else "check-uv",only=a.only)
        if a.op=="uv":
            require(math.isfinite(a.stretch) and a.stretch>=1 and min(a.tiles)>=1001, "Invalid UV settings")
            opts.update(stretch=a.stretch,tiles=a.tiles)
        else:
            opts.update(clearance_to=a.clearance_to)
        data=audit.examine(s,opts,GEOMETRY)
        for row in data["objects"]:
            c=row.get("clearance",{})
            if c.get("minimum") is not None and s.unit_settings.system!="NONE":
                c["minimum_mm"]=c["minimum"]*s.unit_settings.scale_length*1000
        result["audit"]=data
    elif a.op=="views":
        views(s,a,result)
    elif a.op=="segments":
        segments(a,result)
    elif a.op=="deform":
        from base_deform import evaluate
        recipe=read(a.recipe)
        result["recipe_sha256"]=versions.file_hash(a.recipe)
        capture=None
        if a.baseline:
            base=blend(a.baseline)
            capture=[]
            result.update(baseline=str(base), baseline_sha256=versions.file_hash(base))
            versions.reopen(base)
            evaluate(recipe,capture=capture)
            versions.reopen(src)
            require(versions.file_hash(base)==result["baseline_sha256"],"Baseline changed")
        result["deform"]=evaluate(recipe,reference=capture)
    elif a.op=="glb":
        check_glb(src,result)
    else:
        revision(src,a,result)
    require(versions.file_hash(src)==result["sha256"],"Source changed during review")


if __name__=="__main__":
    args=cli()
    args.out=args.out.resolve()
    require(not args.out.is_relative_to(ROOT.parent),"Keep output outside the skill")
    args.out.mkdir(parents=True,exist_ok=False)
    report={"completed":False}
    try:
        main(args,report)
        report["completed"]=True
    except Exception as e:
        report["error"]=str(e)
        raise
    finally:
        (args.out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,
                                                       allow_nan=False)+"\n",encoding="utf-8")
        print("Review:",args.out/"report.json")
