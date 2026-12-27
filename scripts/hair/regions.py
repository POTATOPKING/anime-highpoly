"""Compare local sRGB lightness using the orthographic registration of compare.py."""
import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def image(path):
    im = cv.imdecode(np.fromfile(path, np.uint8), cv.IMREAD_UNCHANGED)
    if im is None or im.dtype != np.uint8 or im.ndim != 3 or im.shape[2] not in (3, 4):
        raise ValueError(f"Expected an 8-bit sRGB image: {path}")
    return im


def region(im, box):
    if len(box) != 4 or any(type(v) is not int for v in box):
        raise ValueError("Use four integer pixel bounds")
    x, y, end_x, end_y = box
    if not (0 <= x < end_x <= im.shape[1] and 0 <= y < end_y <= im.shape[0]):
        raise ValueError(f"Empty or out-of-bounds region {box} for {im.shape[:2]}")
    return im[y:end_y, x:end_x]


def measure(im, box, threshold):
    patch = region(im, box)
    if patch.shape[2] == 4 and (patch[:, :, 3] != 255).any():
        raise ValueError(f"Transparent pixels in {box}. Use opaque plates or move the region.")
    light = cv.cvtColor(patch[:, :, :3], cv.COLOR_BGR2LAB)[:, :, 0] / 2.55
    stats = {f"L{p}": round(float(np.percentile(light, p)), 2) for p in (10, 50, 90)}
    return dict(box=box, dark_pct=round(float((light < threshold).mean() * 100), 2), **stats)


def run(review, prior, current, zones, art=None):
    spec, cfg = read_json(review), read_json(zones)
    key = cfg["view"]
    view = spec["test"][key]["view"]
    design = read_json(review.parent / spec["design"])["views"][key]
    threshold = float(cfg["dark_below"])
    if not 0 <= threshold <= 100 or not cfg["boxes"]:
        raise ValueError("Provide a dark_below value from 0 to 100 and at least one region")
    before, after = [image(p.with_name(p.name + view + ".png")) for p in (prior, current)]
    if before.shape[:2] != after.shape[:2] or list(before.shape[1::-1]) != cfg["size"]:
        raise ValueError("Both render sizes must match size [width,height]")
    x, y, w, h = design["crop"]
    zoom = design.get("zoom", 1)
    if art is not None:
        ref = image(art)
        if ref.shape[:2] != (h * zoom, w * zoom):
            raise ValueError("Registered art dimensions do not match crop and zoom")
    else:
        ref = region(image(review.parent / design["source"]), [x, y, x + w, y + h])
        ref = cv.resize(ref, (w * zoom, h * zoom), interpolation=cv.INTER_CUBIC)
    scale = np.broadcast_to(np.asarray(design["scale"], float), (2,))
    if not np.all(np.isfinite(scale) & (scale > 0)) or not spec["image_width"] > 0:
        raise ValueError("Invalid registration scale")
    ratio = before.shape[1] / spec["image_width"]
    results = {}
    for name, box in cfg["boxes"].items():
        old = measure(before, box, threshold)
        xy = np.reshape(box, (2, 2)) / ratio - spec["origin"] - np.asarray(design["target"])
        mapped = np.rint(xy / scale + design["pivot"]).astype(int).ravel().tolist()
        results[name] = dict(Art=measure(ref, mapped, threshold), Old=old,
                             New=measure(after, box, threshold))
    return dict(view=key, size=cfg["size"], dark_below=threshold, regions=results,
                reference=art.name if art is not None else "crop + OpenCV INTER_CUBIC")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("review", "prior", "current", "zones", "out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--art", type=Path, help="Existing registered, zoomed source crop without annotations")
    args = ap.parse_args()
    report = run(args.review, args.prior, args.current, args.zones, args.art)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
    print(args.out)
