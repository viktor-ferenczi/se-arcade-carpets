"""Panel skins, wedges and stairs in grid coordinates (X right, Y up, Z back)."""

from math import cos, sin, pi
import numpy as np

# Menu labels and the corresponding armor panel profile.
PROFILES = {
    "SidePanel": {
        "Quarter": "Quarter",
        "SlopedSide": "Slope side",
        "SideBase": "2:1 base R",
        "SideTip": "2:1 tip R",
        "SideBaseLeft": "2:1 base L",
        "SideTipLeft": "2:1 tip L",
    },
    "SlopedPanel": {
        "Diagonal": "Diagonal",
        "Base": "2:1 base",
        "Tip": "2:1 tip",
        "HalfDiagonal": "Half slope",
        "HalfBaseRight": "Half base R",
        "HalfTipRight": "Half tip R",
        "HalfBaseLeft": "Half base L",
        "HalfTipLeft": "Half tip L",
    },
    "RoundPanel": {
        "Curve": "Curve",
        "Corner": "Corner",
        "Face": "End cap",
        "Inside": "Inner corner",
    },
}


class Solid:
    def __init__(self):
        self.faces = []
        self.hulls = []

    def face(self, points, uv, outward, carpet=True):
        points = np.array(points, dtype=float)
        uv = np.array(uv, dtype=float)
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        if normal @ outward < 0:
            points, uv = points[::-1], uv[::-1]
        self.faces.append((points, uv, carpet))

    def sheet(self, front, back, uv, omit=()):
        """Join corresponding loops. The thin faces sample a strip along the cut."""
        a, b, uv = map(lambda x: np.array(x, dtype=float), (front, back, uv))
        hull = np.vstack((a, b))
        self.hulls.append(hull)
        center = hull.mean(axis=0)
        for side in (a, b):
            self.face(side, uv, side.mean(axis=0) - center)
        for i in range(len(a)):
            if i in omit:
                continue
            j = (i + 1) % len(a)
            u, v = uv[i], uv[j]
            delta = v - u
            offset = np.array([-delta[1], delta[0]]) / np.linalg.norm(delta) / 512
            rim = np.array([a[i], a[j], b[j], b[i]])
            self.face(rim, [u, v, v + offset, u + offset], rim.mean(axis=0) - center)


def side_panel(key):
    s = Solid()
    if key == "Quarter":
        outline = [(0.5, 0), (1, 0), (1, 0.5), (0.5, 0.5)]
        s.sheet(
            [(x, y, 1) for x, y in outline], [(x, y, 0.96) for x, y in outline], outline
        )
        return s
    if key == "SlopedSide":
        outline = [(0, 0), (1, 0), (0, 1)]
    elif "Base" in key:
        outline = [(0, 0), (1, 0), (1, 1), (0.5, 1)]
    elif "Tip" in key:
        outline = [(0.5, 0), (1, 0), (1, 1)]
    else:
        outline = [(0, 0)] + [(sin(i * pi / 24), cos(i * pi / 24)) for i in range(13)]
    x = 0 if key.endswith("Left") or key == "Face" else 1
    s.sheet(
        [(x, y, z) for z, y in outline],
        [(0.04 if x == 0 else 0.96, y, z) for z, y in outline],
        outline,
    )
    return s


def diagonal(key):
    s = Solid()
    x0, x1 = 0, 1
    if key.startswith("Half"):
        x0, x1 = (0, 0.5) if key.endswith("Left") else (0.5, 1)
    z0, z1 = (0, 1) if "Diagonal" in key else ((0, 0.5) if "Base" in key else (0.5, 1))
    # Offset into the block at the two ends of the run. Paired 2:1 pieces
    # share the same cross section at the mid-height joint.
    dz = 0.04 * np.hypot(1, z1 - z0)

    def layer(low, high, y):
        return [(x0, 0, low), (x1, 0, low), (x1, y, high), (x0, y, high)]

    inner = layer(z0, z1, 1)
    outer = layer(
        z0 + dz, z1 + dz if z1 < 1 else 1, 1 if z1 < 1 else 1 - dz / (z1 - z0)
    )
    s.sheet(inner, outer, [(x0, 0), (x1, 0), (x1, 1), (x0, 1)])
    return s


def curved(key, small):
    s = Solid()
    if key == "Curve":
        count = 12
        for i in range(count):
            u, v = i / count, (i + 1) / count
            uv = [(u, 0), (v, 0), (v, 1), (u, 1)]

            def layer(r):
                return [
                    (1 - r * cos(t * pi / 2), r * sin(t * pi / 2), z) for t, z in uv
                ]

            omit = {1, 3}
            if i == 0:
                omit.remove(3)
            if i == count - 1:
                omit.remove(1)
            s.sheet(layer(1), layer(0.96), uv, omit)
        parts = 1 if small else 2
        s.hulls = [np.vstack(batch) for batch in np.array_split(s.hulls, parts)]
        return s

    # Triangular patches share three quarter-circle boundaries with the
    # straight curve. Split the large collision into four convex sectors.
    n = 12
    sections = [[] for _ in range(1 if small else 4)]

    def coords(i, j):
        return np.array([i, j, n - i - j])

    def surface(t, r):
        arc = np.sin(t * pi / (2 * n))
        a, b, c = arc / np.linalg.norm(arc)
        if key == "Inside":
            a, b, c = np.sqrt(1 - np.array([b, c, a]) ** 2)
        return (1 - r * a, r * b, r * c)

    def patch(a, b, c):
        tri = np.array([a, b, c])
        uv = tri[:, :2] / n
        omit = {i for i in range(3) if np.all(tri[i] + tri[(i + 1) % 3] > 0)}
        s.sheet([surface(t, 1) for t in tri], [surface(t, 0.96) for t in tri], uv, omit)
        mid = tri.mean(axis=0)
        section = 0 if small or mid.max() < n / 2 else 1 + mid.argmax()
        sections[section].append(s.hulls.pop())

    for i in range(n):
        for j in range(n - i):
            a, b, c = coords(i, j), coords(i + 1, j), coords(i, j + 1)
            patch(a, b, c)
            if i + j < n - 1:
                patch(b, c, coords(i + 1, j + 1))
    s.hulls = [np.unique(np.vstack(batch), axis=0) for batch in sections]
    return s


def ramp(run, stairs, small):
    s = Solid()
    steps = 4 if small else 12
    # A continuous walking surface keeps the character from catching on risers.
    s.hulls.append([(x, y, z) for x in (0, 1) for y, z in ((0, 0), (1, 0), (0, run))])

    def span(p, q, out, carpet):
        pts = [(0, *p), (1, *p), (1, *q), (0, *q)]
        # Walking along a stair consumes one extra repeat over the full rise.
        uv = [(x, z - y if stairs and carpet else z) for x, y, z in pts]
        if not carpet:
            uv = [(x, z if out[1] else y) for x, y, z in pts]
        s.face(pts, uv, out, carpet)

    span((0, 0), (0, run), (0, -1, 0), False)
    span((0, 0), (1, 0), (0, 0, -1), False)
    for i in range(steps if stairs else 1):
        start, end = (run * i / steps, run * (i + 1) / steps) if stairs else (0, run)
        h = 1 - i / steps
        if stairs:
            span((h, start), (h, end), (0, 1, 0), True)
            span((h, end), (1 - (i + 1) / steps, end), (0, 0, 1), True)
            side = [(0, start), (h, start), (h, end), (0, end)]
        else:
            span((1, 0), (0, run), (0, 1, 1), True)
            side = [(0, 0), (1, 0), (0, run)]
        for x in (0, 1):
            s.face([(x, y, z) for y, z in side], side, (2 * x - 1, 0, 0), False)
    return s


def shape(kind, key, depth, small):
    if kind in ("Slope", "Stairs"):
        return ramp(depth, kind == "Stairs", small)
    if kind == "SidePanel" or key == "Face":
        return side_panel(key)
    if kind == "SlopedPanel":
        return diagonal(key)
    return curved(key, small)
