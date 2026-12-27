"""Blender-only Celeste sample. The optional HairMesh adapter is independent."""
import json
from math import pi, sin, cos
from mathutils import Vector


def hairwalls(pairs, save, step):
    save.with_suffix(".json").write_text(json.dumps(pairs, indent=1), "utf8")
    out = []
    for name, a, b in pairs:
        vertices, faces = [], []
        for i, (left, right) in enumerate(zip(a, b)):
            left, right = Vector(left), Vector(right)
            tangent = Vector(a[min(i+1,len(a)-1)]) - Vector(a[max(i-1,0)])
            outward = tangent.cross(right-left).normalized()
            if outward.dot((left+right)*0.5 - Vector((0,0,1))) < 0:
                outward.negate()
            for j in range(7):
                u = j / 6
                pt = left.lerp(right,u) + outward * (0.12 * sin(pi*u) * (right-left).length)
                vertices.append(tuple(pt))
                if i and j:
                    k = i*7+j
                    faces.append((k-8,k-7,k,k-1))
        out.append((vertices, faces))
    return out


def ornament(obj, gold, jade):
    # Same proportion as orbit.sculta, directly in Celeste's scene units.
    for name, radius, thick in (("Orbit", .24, .018), ("Inner", .16, .0072)):
        points, faces = [], []
        for i in range(64):
            a = 2*pi*i/64
            for j in range(12):
                t = 2*pi*j/12
                r = radius + thick*cos(t)
                points.append((r*cos(a), -.588 + thick*sin(t), -1.06 + r*sin(a)))
                k = i*12
                l = ((i+1)%64)*12
                faces.append((k+j,k+(j+1)%12,l+(j+1)%12,l+j))
        obj(name, points, faces, gold)
    pts = [(.11*cos(i*pi/3),y,-1.06+.11*sin(i*pi/3)) for y in (-.613,-.563) for i in range(6)]
    fs = [tuple(range(6)),tuple(range(11,5,-1))]
    fs.extend((i,i+6,(i+1)%6+6,(i+1)%6) for i in range(6))
    stone = obj("Crystal",pts,fs,jade)
    stone.data.polygons.foreach_set("use_smooth",[False]*len(fs))
