"""Measure corresponding visible polylines in registered reference pixels.

Usage: python contour_pairs.py pairs.json distances.json
Input: [{"view":"F","id":"eye.L.iris.outer.1","target":[[0,0],[3,1]],
         "observed":[[0,1],[3,2]]}]. Split at occlusions. Use [] for a missing side.
Each direction samples the source at <=0.25 px and measures to the opposite
segments. No registration, threshold, cross-ID matching or automatic approval.
"""
import argparse
import json
from pathlib import Path

import numpy as np


def curve(points):
    if not isinstance(points, list):
        raise ValueError("Expected a point list, or [] for no visible segment")
    if not points:
        return None
    p = np.asarray(points, dtype=float)
    if p.ndim != 2 or p.shape[1] != 2 or not np.isfinite(p).all():
        raise ValueError("Each point must be a finite [x,y] pixel pair")
    return p[np.r_[True, np.any(np.diff(p, axis=0) != 0, axis=1)]]


def directed(p, q):
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    sample = np.linspace(0., arc[-1], 1 + int(np.ceil(arc[-1] * 4)))
    xy = np.column_stack([np.interp(sample, arc, axis) for axis in p.T])
    if len(q) == 1:
        hits = np.broadcast_to(q, xy.shape)
    else:
        # Test true segments, so a straight line with sparse handles is not penalized.
        a = q[:-1]
        v = np.diff(q, axis=0)
        den = np.sum(v*v, axis=1)
        hits = np.empty_like(xy)
        batch = max(1, 131072 // len(v))
        for i in range(0, len(xy), batch):
            block = xy[i:i+batch]
            diff = block[:, None, :] - a
            t = np.clip(np.einsum('ijk,jk->ij', diff, v)/den, 0., 1.)
            proj = a + t[..., None]*v
            j = np.argmin(np.sum((block[:, None, :]-proj)**2, axis=2), axis=1)
            hits[i:i+batch] = proj[np.arange(len(j)), j]
    d = np.linalg.norm(xy-hits, axis=1)
    peak = int(d.argmax())
    return dict(mean=float(d.mean()), p95=float(np.percentile(d, 95)),
                maximum=float(d[peak]), source_xy=xy[peak].tolist(),
                nearest_xy=hits[peak].tolist(), samples=len(xy))


def measure(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide a non-empty array of paired segments")
    result = []
    seen = set()
    for row in rows:
        key = row['view'], row['id']
        if not all(isinstance(t, str) and t.strip() for t in key) or key in seen:
            raise ValueError(f"Empty or repeated (view, id): {key}")
        seen.add(key)
        p, q = curve(row['target']), curve(row['observed'])
        entry = dict(view=key[0], id=key[1])
        if p is None or q is None:
            entry['status'] = ('unmeasurable' if p is q else
                               'missing_observed' if q is None else 'extra_observed')
        else:
            entry.update(status='measured', target_to_observed=directed(p, q),
                         observed_to_target=directed(q, p))
        result.append(entry)
    return dict(unit='original_reference_px', segments=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pairs', type=Path)
    parser.add_argument('distances', type=Path)
    args = parser.parse_args()
    if args.pairs.resolve() == args.distances.resolve():
        parser.error("Keep the input and output separate")
    output = measure(json.loads(args.pairs.read_text(encoding='utf-8-sig')))
    args.distances.write_text(json.dumps(output, ensure_ascii=False, indent=2,
                                         allow_nan=False)+'\n', encoding='utf-8')
