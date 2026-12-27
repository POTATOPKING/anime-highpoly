"""PNG utilities for Blender. Arrays start at the top left, independent of display transform."""
from pathlib import Path
import struct, zlib, hashlib
import numpy as np
import bpy

VIEWS = ('Front', 'Side', 'Back')
KINDS = ('Color', 'Clay', 'Depth')

def require(test, message):
    if not test:
        raise ValueError(message)

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def pixels(path):
    img = bpy.data.images.load(str(path), check_existing=False)
    try:
        img.colorspace_settings.name = 'Non-Color'
        img.alpha_mode = 'STRAIGHT'
        w, h = img.size
        require(w and h, f'Cannot read {path}')
        a = np.empty(w*h*4, np.float32)
        img.pixels.foreach_get(a)
        return a.reshape(h,w,4)[::-1].copy()
    finally:
        bpy.data.images.remove(img)

def png(path, a):
    # Write raw RGB8 or linear gray16. Never apply the scene's filmic transform to depth.
    h, w = a.shape[:2]
    gray = a.ndim == 2
    def chunk(k, payload):
        return struct.pack('>I',len(payload))+k+payload+struct.pack('>I',zlib.crc32(k+payload))
    raw = np.rint(np.clip(a,0,1)*(65535 if gray else 255)).astype('>u2' if gray else 'u1')
    rows = b''.join(b'\0'+row.tobytes() for row in raw)
    header = struct.pack('>IIBBBBB', w,h,16 if gray else 8,0 if gray else 2,0,0,0)
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(rows,4))+chunk(b'IEND',b''))
