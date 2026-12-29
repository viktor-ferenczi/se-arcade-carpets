"""Write SE's indexed MWM format for a six-face Forma solid."""

from pathlib import Path
from struct import pack, pack_into, unpack_from
from tempfile import TemporaryDirectory
from zlib import crc32
import subprocess
import numpy as np


def box(width, height, depth, cell, cells):
    x = (width - cells) / 2
    y = (height - 1) / 2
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
        "ModelBvh": bvh(lo, hi),
        "ModelInfo": pack("<ii3f", 12, 24, *(hi - lo)),
        "BlendIndices": zero,
        "BlendWeights": zero,
        "Animations": zero * 2,
        "Bones": zero,
        "BoneMapping": zero,
        "HavokCollisionGeometry": collision(lo, hi),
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
