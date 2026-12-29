"""Write SE's indexed MWM format for carpet blocks and panels."""

from pathlib import Path
from struct import pack, pack_into, unpack_from
from tempfile import TemporaryDirectory
from zlib import crc32
import subprocess
import numpy as np


def box(width, height, depth, cell, cells, centered=False):
    x = (width - cells) / 2
    y = -height / 2 if centered else (height - 1) / 2
    with TemporaryDirectory() as work:
        source = Path(work) / "Carpet.forma"
        mesh = source.with_suffix(".obj")
        source.write_text(
            f"Carpet = box({width*cell},{depth*cell},{height*cell},at=({x*cell},0,{y*cell}))\n"
        )
        subprocess.run(
            ["forma", "eval", "--strict", "--scene", "--out", mesh, source],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        vertices = []
        faces = []
        for line in mesh.read_text().splitlines():
            tag, *data = line.split()
            if tag == "v":
                a, b, c = map(float, data)
                vertices.append((a, c, -b))
            elif tag == "f":
                faces.append([vertices[int(i) - 1] for i in data])
        return np.array(faces)


def collision(lo, hi):
    # The local SE toolchain's convex cube needs meters in game. It stores two sets
    # of four vertices in XYZ structure-of-arrays order and six support planes.
    data = bytearray(Path(__file__).with_name("SEToolchainCube.hkt").read_bytes())
    center = (lo + hi) / 2
    radius = (hi - lo) / 2
    pack_into("<3f", data, 6907, *radius)
    pack_into("<3f", data, 6923, *center)
    for start in (6942, 6991):
        for i in range(12):
            offset = start + i * 4
            axis = i // 4
            positive = unpack_from("<f", data, offset)[0] > 0
            pack_into("<f", data, offset, (hi if positive else lo)[axis])
    for offset in range(7042, 7138, 16):
        normal = np.array(unpack_from("<3f", data, offset))
        pack_into("<f", data, offset + 12, -normal @ center - abs(normal) @ radius)
    return blob(data)


def integer(n):
    return pack("<i", n)


def blob(data):
    return integer(len(data)) + data


def string(s):
    data = s.encode("ascii")
    assert len(data) < 128
    return bytes([len(data)]) + data


def direction(v):
    x, y, z = v
    return pack(
        "<HH",
        round((x + 1) * 16383.5) | (32768 if z > 0 else 0),
        round((y + 1) * 16383.5),
    )


def part(name, indices):
    if name == "Armor":
        path = r"Textures\Models\Cubes\armor\LargeLightSlopePlateSlab"
        maps = [path + "_" + s + ".DDS" for s in ("cm", "ng", "add")]
    else:
        folder = "Textures\\ArcadeCarpets\\"
        maps = [folder + s + ".dds" for s in (name + "_cm", "Pile_ng", name + "_add")]
    material = string("ArcadeCarpets" + name) + integer(3)
    for key, path in zip(
        ("ColorMetalTexture", "NormalGlossTexture", "AddMapsTexture"), maps
    ):
        material += string(key) + string(path)
    material += integer(0) + string("MESH")
    return (
        pack("<I", crc32(material))
        + integer(len(indices))
        + b"".join(map(integer, indices))
        + b"\1"
        + material
    )


def bvh(lo, hi):
    # One branch and two leaves suffice for twelve triangles.
    data = pack("<i9f", 3, *lo, *hi, *(65535 / (hi - lo)))
    for ids in ((-3,), range(6), range(6, 12)):
        data += (
            integer(len(ids))
            + b"".join(map(integer, ids))
            + pack("<6H", 0, 0, 0, 65535, 65535, 65535)
        )
    return blob(data)


def write(path, faces, cell, pattern, panel):
    lo = faces.min(axis=(0, 1))
    hi = faces.max(axis=(0, 1))
    streams = {
        k: bytearray(integer(24))
        for k in ("Vertices", "Normals", "TexCoords0", "Binormals", "Tangents")
    }
    parts = {}
    for i, face in enumerate(faces):
        a, b, c, _ = face
        normal = np.sign(np.cross(b - a, c - a))
        axis = abs(normal).argmax()
        carpet = panel or normal[1] == 1
        indices = parts.setdefault(pattern if carpet else "Armor", [])
        indices.extend(4 * i + j for j in (0, 2, 1, 0, 3, 2))
        for point in face:
            u, v = (0, 2) if axis == 1 else (2, 1) if axis == 0 else (0, 1)
            uv = (point - lo) / cell
            tangent = np.eye(3)[u]
            bitangent = np.eye(3)[v]
            if panel and axis != 1:
                # A narrow strip along the cut preserves the print at the edge.
                uv[1] = uv[axis] + (hi[1] - point[1]) / (hi[1] - lo[1]) / 256
                bitangent = -bitangent
                if axis == 0:
                    u, v = 1, 2
                    tangent, bitangent = bitangent, tangent
            streams["Vertices"] += pack("<4e", *point, 1)
            streams["Normals"] += direction(normal)
            streams["TexCoords0"] += pack("<2e", uv[u], uv[v])
            streams["Tangents"] += direction(tangent)
            streams["Binormals"] += direction(-bitangent)
    assemble(path, streams, parts, lo, hi, collision(lo, hi), bvh(lo, hi))


def tree(points):
    # Quantized Bullet nodes use a negative subtree size for internal nodes.
    lo = points.min(axis=(0, 1)) - 0.01
    hi = points.max(axis=(0, 1)) + 0.01
    scale = 65535 / (hi - lo)
    nodes = []

    def visit(ids):
        slot = len(nodes)
        nodes.append(None)
        triangles = points[ids]
        a = triangles.min(axis=(0, 1))
        b = triangles.max(axis=(0, 1))
        if len(ids) > 6:
            axis = (b - a).argmax()
            order = ids[triangles[:, :, axis].mean(axis=1).argsort()]
            mid = len(order) // 2
            visit(order[:mid])
            visit(order[mid:])
            ids = [slot - len(nodes)]
        bounds = np.r_[np.floor((a - lo) * scale), np.ceil((b - lo) * scale)].astype(
            int
        )
        nodes[slot] = pack(f"<i{len(ids)}i6H", len(ids), *ids, *bounds)

    visit(np.arange(len(points)))
    return blob(pack("<i9f", len(nodes), *lo, *hi, *scale) + b"".join(nodes))


def surface(path, solid, depth, cell, pattern, hkt):
    streams = {
        k: bytearray()
        for k in ("Vertices", "Normals", "TexCoords0", "Binormals", "Tangents")
    }
    parts = {}
    positions = []

    def unit(v):
        length = np.linalg.norm(v)
        if length < 1e-10:
            raise ValueError(f"Degenerate triangle in {path}")
        return v / length

    for points, uv, carpet in solid.faces:
        p = (points - [0.5, 0.5, depth / 2]) * cell
        indices = parts.setdefault(pattern if carpet else "Armor", [])
        for i in range(1, len(p) - 1):
            order = [0, i, i + 1]
            a, b, c = p[order]
            normal = unit(np.cross(b - a, c - a))
            t0, t1, t2 = uv[order]
            tangent, bitangent = np.linalg.solve([t1 - t0, t2 - t0], [b - a, c - a])
            tangent = unit(tangent)
            binormal = unit(np.cross(tangent, normal))
            if binormal @ bitangent > 0:
                binormal = -binormal
            for j in (0, i + 1, i):
                indices.append(len(positions))
                positions.append(p[j])
                streams["Vertices"] += pack("<4e", *p[j], 1)
                streams["Normals"] += direction(normal)
                streams["TexCoords0"] += pack("<2e", *uv[j])
                streams["Tangents"] += direction(tangent)
                streams["Binormals"] += direction(binormal)
    for k, data in streams.items():
        streams[k] = integer(len(positions)) + data
    points = np.array(positions)
    triangles = points[
        np.array([ids for group in parts.values() for ids in group])
    ].reshape(-1, 3, 3)
    assemble(
        path, streams, parts, points.min(0), points.max(0), blob(hkt), tree(triangles)
    )


def assemble(path, streams, parts, lo, hi, collision_data, tree_data):
    triangles = sum(len(group) for group in parts.values()) // 3
    count = unpack_from("<i", streams["Vertices"])[0]
    zero = integer(0)
    tags = {
        "Dummies": zero,
        **streams,
        "TexCoords1": zero,
        "RescaleFactor": pack("<f", 1),
        "UseChannelTextures": b"\0",
        "BoundingBox": pack("<6f", *lo, *hi),
        "BoundingSphere": pack("<4f", *((hi + lo) / 2), np.linalg.norm(hi - lo) / 2),
        "SwapWindingOrder": b"\0",
        "MeshParts": integer(len(parts))
        + b"".join(part(k, v) for k, v in parts.items()),
        "Sections": zero,
        "ModelBvh": tree_data,
        "ModelInfo": pack("<ii3f", triangles, count, *(hi - lo)),
        "BlendIndices": zero,
        "BlendWeights": zero,
        "Animations": zero * 2,
        "Bones": zero,
        "BoneMapping": zero,
        "HavokCollisionGeometry": collision_data,
        "PatternScale": pack("<f", 1),
        "LODs": zero,
    }
    header = (
        string("Debug") + integer(1) + string("Version:01157001") + integer(len(tags))
    )
    pos = len(header) + sum(len(string(k)) + 4 for k in tags)
    body = bytearray()
    for k, data in tags.items():
        header += string(k) + integer(pos + len(body))
        body += string(k) + data
    path.write_bytes(header + body)
