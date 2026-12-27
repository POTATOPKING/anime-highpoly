"""Static fold guide in a vertical plane, y increasing down. No cloth collision or dynamics."""
from math import asinh, hypot, isclose, isfinite, sinh, sqrt


def hanging_arc(start, end, length, count=65):
    """Sample a uniform hanging string in (horizontal distance, downward height).
    Supply two anchors and the rest length in the same units. Endpoints are exact.
    """
    x0, y0 = start
    x1, y1 = end
    if type(count) is not int or count < 2:
        raise ValueError("count must be an integer >= 2")
    if not all(isfinite(v) for v in (x0, y0, x1, y1, length)):
        raise ValueError("Expected finite coordinates and length")
    dx, dy = x1 - x0, y1 - y0
    span = abs(dx)
    chord = hypot(dx, dy)
    if not span or not isfinite(chord):
        raise ValueError("A hanging arc needs distinct horizontal supports")
    straight = isclose(chord, length, rel_tol=1e-12)
    if length < chord and not straight:
        raise ValueError("Length shorter than anchor distance")
    if not straight:
        # sinh(u)/u = sqrt(length^2 - dy^2)/span, u = span/(2a).
        ratio = sqrt((length - abs(dy)) / span) * sqrt((length + abs(dy)) / span)
        if not isfinite(ratio):
            raise ValueError("Unsupported length to span ratio")
        lo, hi = 0., 1.
        while sinh(hi) / hi < ratio:
            hi *= 2
            if hi > 512:
                raise ValueError("Unsupported length to span ratio")
        for _ in range(64):
            u = (lo + hi) / 2
            if sinh(u) / u < ratio:
                lo = u
            else:
                hi = u
        tilt = asinh((dy / span) / ratio)
    pts = [(x0, y0)]
    for i in range(1, count - 1):
        t = i / (count - 1)
        h = dy * t if straight else (span / u) * sinh(u*t) * sinh(u*(1-t) + tilt)
        pts.append((x0 + dx*t, y0 + h))
    pts.append((x1, y1))
    return pts
