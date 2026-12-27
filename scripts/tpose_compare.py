"""Compare measured T-pose triptychs. All widths are positive distances.
Use the same scale and row origin within a triptych. Y increases downwards.
_l and _r denote the character's left and right. arm = joint center,
shoulder = acromion, trim = visible shoulder ornament span.
Omit hidden points. See references/three-plates.md for the JSON layout.
"""
import argparse
import json
import math
from pathlib import Path

VIEWS = ("front", "side", "back")
LEVELS = ["scalp_y", "eye_y", "chin_y", "waist_y", "sole_y", "hem_y"]
LEVELS += [f"{k}_{s}_y" for s in ("l", "r")
           for k in ("shoulder", "arm", "elbow", "wrist", "sleeve")]
WIDTHS = ["head_w", "shoulder_w", "trim_w", "span_w", "hem_w", "crown_w",
          "hand_l_length", "hand_r_length"]


def measure(view, data):
    if not isinstance(data, dict):
        raise ValueError(f"{view} must be an object")
    for key, value in data.items():
        if key not in LEVELS + WIDTHS:
            raise ValueError(f"Unknown landmark {view}.{key}")
        if value is None:
            continue
        if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Bad number for {view}.{key}")
        if key in WIDTHS and (value == 0 or view == "side"):
            raise ValueError(f"Use positive distances in front/back only: {view}.{key}")
    y = {k: v for k, v in data.items() if v is not None}
    ordered = [y[k] for k in ("scalp_y", "eye_y", "chin_y", "sole_y") if k in y]
    if any(a >= b for a, b in zip(ordered, ordered[1:])):
        raise ValueError(f"Check scalp, eye, chin and sole order in {view}")
    ratios, offsets = {}, {}

    def diff(upper, lower):
        if upper in y and lower in y:
            return y[lower] - y[upper]

    def ratio(name, num, den):
        if num is not None and den:
            ratios[name] = num / den

    height = diff("scalp_y", "sole_y")
    head = diff("scalp_y", "chin_y")
    ratio("clothed_height_in_heads", height, head)
    ratio("eye_chin_over_chin_sole", diff("eye_y", "chin_y"), diff("chin_y", "sole_y"))
    ratio("shoulder_over_head_width", y.get("shoulder_w"), y.get("head_w"))
    ratio("eye_chin_over_trim", diff("eye_y", "chin_y"), y.get("trim_w"))
    for k in WIDTHS:
        ratio(k + "_over_height", y.get(k), height)
    for s in ("l", "r"):
        for start, end in (("chin", "shoulder_" + s), ("arm_" + s, "elbow_" + s),
                           ("arm_" + s, "wrist_" + s), ("wrist_" + s, "sleeve_" + s)):
            dist = diff(start + "_y", end + "_y")
            if dist is not None:
                key = start + "_to_" + end
                offsets[key] = dist
                ratio(key + "_over_head_height", dist, head)
    return {"points_px": y, "missing": [k for k in LEVELS + ([] if view == "side" else WIDTHS)
                                       if k not in y], "offsets_px": offsets, "ratios": ratios}


def delta(new, old):
    return {k: round(v - old[k], 6) for k, v in new.items() if k in old}


def audit(sheet):
    if not isinstance(sheet, dict) or not isinstance(sheet.get("source"), str) or not sheet["source"].strip():
        raise ValueError("Name the source plate and revision")
    extra = set(sheet) - {"source", "notes", *VIEWS}
    if extra:
        raise ValueError(f"Unknown sheet keys: {sorted(extra)}")
    views = {k: measure(k, sheet[k]) for k in VIEWS}
    if not any(v["points_px"] for v in views.values()):
        raise ValueError("No measurements supplied")
    points = {k: v["points_px"] for k, v in views.items()}
    pairs = {(a + "_minus_" + b): delta(points[a], points[b]) for a, b in
             (("side", "front"), ("back", "front"), ("back", "side"))}
    return {"source": sheet["source"], "notes": sheet.get("notes", ""),
            "views": views, "registered_deltas_px": pairs}


def compare(candidate, reference=None):
    report = {"user_approved": False, "candidate": audit(candidate)}
    if reference is not None:
        report["reference"] = audit(reference)
        result = {}
        for v in VIEWS:
            c = report["candidate"]["views"][v]["ratios"]
            b = report["reference"]["views"][v]["ratios"]
            result[v] = {"delta": delta(c, b), "unpaired": sorted(set(c) ^ set(b))}
        report["candidate_minus_reference"] = result
        if not any(record["delta"] for record in result.values()):
            report["warning"] = "No comparable ratios. Check marks and occlusions."
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog="Fields: " + ", ".join(LEVELS + WIDTHS))
    p.add_argument("candidate", type=Path)
    p.add_argument("--reference", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    try:
        def load(path):
            return json.loads(path.read_text(encoding="utf-8-sig"))
        result = compare(load(a.candidate), load(a.reference) if a.reference else None)
        payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        with a.out.open("x", encoding="utf8") as f:
            f.write(payload + "\n")
        print(result.get("warning", "Review measured deltas and unmeasured landmarks."), a.out)
    except (OSError, ValueError, KeyError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
