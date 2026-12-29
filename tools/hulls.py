"""Rebuild the non-box collision library with a file-capable Havok binding."""

import ctypes as C
from pathlib import Path
import sys
import tempfile
import os
import numpy as np
from shapes import PROFILES, shape

OUT = Path(__file__).resolve().parent / "Hulls"


def key(kind, profile, depth, grid):
    return (f"Ramp{depth}" if kind in ("Slope", "Stairs") else profile) + grid


def vertices(solid, depth, cell):
    return [
        np.ascontiguousarray((np.array(p) - [0.5, 0.5, depth / 2]) * cell, dtype="<f4")
        for p in solid.hulls
    ]


def generate(lib):
    ptr = C.c_void_p

    def function(name, result, *args):
        f = getattr(lib, name)
        f.restype = result
        f.argtypes = args
        return f

    create = function(
        "HkConvexVerticesShape_CreateWithRadius", ptr, ptr, C.c_int, C.c_bool, C.c_float
    )
    combine = function("HkListShape_Create", ptr, ptr, C.c_int, C.c_int)
    write = function(
        "HkShapeLoader_SaveShapesListToFile", C.c_bool, C.c_char_p, ptr, C.c_bool
    )
    release = function("HkReferenceObject_RemoveReference", None, ptr)
    OUT.mkdir(exist_ok=True)
    profiles = [(kind, p, 1) for kind, group in PROFILES.items() for p in group] + [
        ("Slope", "", d) for d in (1, 2, 3)
    ]
    for kind, profile, depth in profiles:
        for grid, cell in [("Large", 2.5), ("Small", 0.5)]:
            parts = vertices(shape(kind, profile, depth, grid == "Small"), depth, cell)
            children = (ptr * len(parts))(
                *(create(p.ctypes.data, len(p), False, 0) for p in parts)
            )
            if not all(children):
                raise RuntimeError(profile)
            group = combine(children, len(parts), 0)
            path = Path("shape.hkt")
            if not write(bytes(path), group, False) or not path.is_file():
                raise RuntimeError("Havok file output unavailable")
            release(group)
            (OUT / (key(kind, profile, depth, grid) + ".hkt")).write_bytes(
                path.read_bytes()
            )
            path.unlink()


if __name__ == "__main__":
    lib = C.CDLL(str(Path(sys.argv[1]).resolve()))
    game = Path(sys.argv[2]).resolve()
    with tempfile.TemporaryDirectory() as work:
        previous = Path.cwd()
        try:
            os.chdir(work)
            lib.Init(bytes(game), bytes(Path(work) / "havok.sidecar"))
            lib.HkBaseSystem_Init(16777216, None, False)
            try:
                generate(lib)
            finally:
                lib.HkBaseSystem_Quit()
        finally:
            os.chdir(previous)
