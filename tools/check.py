"""Verify the shipped files independently from Forma and the generator."""

from io import BytesIO
from pathlib import Path
from struct import unpack, unpack_from
from xml.etree import ElementTree as ET
import numpy as np

MOD = Path(__file__).resolve().parents[1] / "Mod"


def integer(stream):
    return unpack("<i", stream.read(4))[0]


def text(stream):
    return stream.read(stream.read(1)[0]).decode()


def mesh(path):
    stream = BytesIO(path.read_bytes())
    assert text(stream) == "Debug" and integer(stream) == 1
    assert text(stream) == "Version:01157001"
    offsets = {text(stream): integer(stream) for _ in range(integer(stream))}

    def tag(name):
        stream.seek(offsets[name])
        assert text(stream) == name

    def vectors(name, n):
        tag(name)
        assert integer(stream) == 24
        return (
            np.frombuffer(stream.read(24 * n * 2), "<f2").reshape(6, 4, n).astype(float)
        )

    xyz = vectors("Vertices", 4)[:, :, :3]
    uv = vectors("TexCoords0", 2)
    tag("HavokCollisionGeometry")
    hull = stream.read(integer(stream))
    corners = np.vstack(
        [
            np.array(unpack_from("<12f", hull, offset)).reshape(3, 4).T
            for offset in (6942, 6991)
        ]
    )
    np.testing.assert_allclose(
        np.unique(xyz.reshape(-1, 3), axis=0),
        corners[np.lexsort(corners.T[::-1])],
        atol=0.0005,
    )
    tag("MeshParts")
    materials = {}
    for _ in range(integer(stream)):
        integer(stream)
        indices = [integer(stream) for _ in range(integer(stream))]
        assert stream.read(1) == b"\1"
        name = text(stream)
        textures = {text(stream): text(stream) for _ in range(integer(stream))}
        if name == "ArcadeCarpetsArmor":
            assert all("LargeLightSlopePlateSlab" in p for p in textures.values())
        else:
            assert all(
                (MOD / path.replace("\\", "/")).is_file() for path in textures.values()
            )
        assert integer(stream) == 0 and text(stream) == "MESH"
        for i in indices:
            assert 0 <= i < 24 and materials.setdefault(i // 4, name) == name
    return xyz, uv, materials


def verify(block, pattern, kind, w, d, grid):
    path = MOD / block.findtext("Model").replace("\\", "/")
    assert (MOD / block.findtext("Icon").replace("\\", "/")).exists()
    assert path.stem == block.findtext("Id/SubtypeId")
    cell = 2.5 if grid == "Large" else 0.5
    width = w / 2 if kind == "HalfPanel" else w
    height = {"Block": 1, "HalfBlock": 0.5, "Panel": 0.04, "HalfPanel": 0.04}[kind]
    cells = int(np.ceil(width))
    assert block.find("Size").attrib == dict(x=str(cells), y="1", z=str(d))
    low = np.array([-cells / 2, -0.5, -d / 2])
    xyz, uv, materials = mesh(path)
    local = xyz / cell - low
    np.testing.assert_allclose(local.min(axis=(0, 1)), 0, atol=0.00025)
    np.testing.assert_allclose(local.max(axis=(0, 1)), [width, height, d], atol=0.00025)
    for i, face in enumerate(local):
        a, b, c, _ = uv[i]
        assert abs(np.linalg.det([a - b, c - b])) > 0
        top = np.allclose(face[:, 1], height, atol=0.00025)
        panel = "Panel" in kind
        assert materials[i] == "ArcadeCarpets" + (pattern if panel or top else "Armor")
        if top or panel and np.allclose(face[:, 1], 0):
            np.testing.assert_array_equal(uv[i], face[:, [0, 2]])
        elif panel:
            mask = face[:, 1] > 0.01
            np.testing.assert_array_equal(uv[i, mask], face[mask][:, [0, 2]])


def edges(name):
    with (MOD / "Textures/ArcadeCarpets" / (name + ".dds")).open("rb") as f:
        assert f.read(4) == b"DDS "
        header = unpack("<31I", f.read(124))
        size = header[2]
        assert size == header[3] == 512 and header[6] == 10
        while size:
            data = np.frombuffer(f.read(size * size * 4), "uint8").reshape(
                size, size, 4
            )
            if size == 512 and name.endswith("_cm"):
                # The ring centers are shared by four corners or two edge halves.
                for column in (0, size // 2):
                    assert data[0, column, :3].max() > 100, (name, column)
            for k in range(4):
                np.testing.assert_array_equal(data[0], np.rot90(data, k)[-1])
                np.testing.assert_array_equal(data[0], np.rot90(data, k)[0, ::-1])
            size //= 2
        assert not f.read()


def main():
    root = ET.parse(MOD / "Data/ArcadeCarpets.sbc")
    blocks = {
        b.findtext("Id/SubtypeId"): b for b in root.findall("CubeBlocks/Definition")
    }
    assert len(blocks) == len(root.findall("CubeBlocks/Definition")) == 144
    groups = root.findall("BlockVariantGroups/BlockVariantGroup")
    assert len(groups) == 8
    assert sorted(
        b.get("Subtype") for g in groups for b in g.findall("Blocks/Block")
    ) == sorted(blocks)
    assert sorted(s.text for s in root.findall(".//ItemIds/string")) == sorted(
        "CubeBlock/" + k for k in blocks
    )
    for pattern in ("Laser", "Bowling"):
        for suffix in ("_cm", "_add"):
            edges(pattern + suffix)
        for kind in ("Block", "HalfBlock", "Panel", "HalfPanel"):
            for d, widths in [(1, [1]), (2, [1]), (3, [1, 2, 3]), (5, [1, 2, 3, 5])]:
                for w in widths:
                    for grid in ("Large", "Small"):
                        base = f"ArcadeCarpets{pattern}{kind}{w}x{d}"
                        b = blocks[base + grid]
                        assert (
                            b.findtext("BlockPairName") == base
                            and b.findtext("CubeSize") == grid
                        )
                        verify(b, pattern, kind, w, d, grid)
    edges("Pile_ng")
    print(
        "PASS: 144 meshes, hulls and UV maps, 8 groups, 50 mip levels at four rotations"
    )


if __name__ == "__main__":
    main()
