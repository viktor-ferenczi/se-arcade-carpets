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


def mesh(path, triangles=False):
    stream = BytesIO(path.read_bytes())
    assert text(stream) == "Debug" and integer(stream) == 1
    assert text(stream) == "Version:01157001"
    offsets = {text(stream): integer(stream) for _ in range(integer(stream))}

    def tag(name):
        stream.seek(offsets[name])
        assert text(stream) == name

    def vectors(name, n):
        tag(name)
        count = integer(stream)
        width = 3 if triangles else 4
        return (
            np.frombuffer(stream.read(count * n * 2), "<f2")
            .reshape(-1, width, n)
            .astype(float)
        )

    xyz = vectors("Vertices", 4)[:, :, :3]
    uv = vectors("TexCoords0", 2)
    tag("HavokCollisionGeometry")
    hull = stream.read(integer(stream))
    if triangles:
        assert b"hkpConvexVerticesShape" in hull
    else:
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
    width = xyz.shape[1]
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
            assert (
                0 <= i < xyz.shape[0] * width
                and materials.setdefault(i // width, name) == name
            )
    return xyz, uv, materials


def verify(block, pattern, kind, w, d, grid):
    path = MOD / block.findtext("Model").replace("\\", "/")
    assert (MOD / block.findtext("Icon").replace("\\", "/")).exists()
    assert path.stem == block.findtext("Id/SubtypeId")
    cell = 2.5 if grid == "Large" else 0.5
    width = w / 2 if kind.startswith("Half") and "Panel" in kind else w
    height = {"Block": 1, "HalfBlock": 0.5}.get(kind, 0.04)
    cells = int(np.ceil(width))
    assert block.find("Size").attrib == dict(x=str(cells), y="1", z=str(d))
    low = np.array([-cells / 2, -0.5, -d / 2])
    if "Center" in kind:
        low[1] = -height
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


def levels(path, expected):
    from PIL import Image

    with path.open("rb") as f:
        assert f.read(4) == b"DDS "
        header = unpack("<31I", f.read(124))
        size = header[2]
        assert size == header[3] == expected and header[6] == size.bit_length()
        assert header[20] == int.from_bytes(b"DX10", "little")
        fmt = 98 if path.stem.endswith("_ng") else 99
        assert unpack("<5I", f.read(20)) == (fmt, 3, 0, 1, 0)
        while size:
            data = f.read(max(4, size) ** 2)
            yield np.asarray(
                Image.frombytes("RGBA", (size, size), data, "bcn", (7, "BC7"))
            )
            size //= 2
        assert not f.read()


def edges(name):
    for data in levels(MOD / "Textures/ArcadeCarpets" / (name + ".dds"), 512):
        if len(data) == 512 and name.endswith("_cm"):
            # The ring centers are shared by four corners or two edge halves.
            for column in (0, len(data) // 2):
                assert data[0, column, :3].max() > 100, (name, column)
        for k in range(4):
            np.testing.assert_array_equal(data[0], np.rot90(data, k)[-1])
            np.testing.assert_array_equal(data[0], np.rot90(data, k)[0, ::-1])


def check_surface(block):
    path = MOD / block.findtext("Model").replace("\\", "/")
    assert path.stem == block.findtext("Id/SubtypeId")
    assert (MOD / block.findtext("Icon").replace("\\", "/")).is_file()
    xyz, uv, materials = mesh(path, True)
    depth = int(block.find("Size").get("z"))
    scale = 2.5 if block.findtext("CubeSize") == "Large" else 0.5
    local = xyz / scale + [0.5, 0.5, depth / 2]
    assert np.all(local >= -0.001) and np.all(local <= [1.001, 1.001, depth + 0.001])
    assert np.all(abs(np.linalg.det(uv[:, 1:] - uv[:, :1])) > 1e-9), path
    normal = np.cross(xyz[:, 2] - xyz[:, 0], xyz[:, 1] - xyz[:, 0])
    assert np.all(np.linalg.norm(normal, axis=1) > 1e-9), path
    stairs = "Stairs" in path.stem
    panel = "Panel" in path.stem
    carpet = "ArcadeCarpets" + ("Bowling" if "Bowling" in path.stem else "Laser")
    for i, face in enumerate(local):
        top = normal[i, 1] > 0
        riser = stairs and normal[i, 2] > 0
        assert materials[i] == (
            carpet if panel or top or riser else "ArcadeCarpetsArmor"
        )
        if not panel and (top or riser):
            expected = face[:, [0, 2]].copy()
            if stairs:
                expected[:, 1] -= face[:, 1]
            np.testing.assert_allclose(uv[i], expected, atol=0.002)
    if stairs:
        assert sum(normal[:, 1] > 0) == (24 if scale == 2.5 else 8)
    if panel:
        from collections import Counter

        seams = Counter()
        for triangle in xyz:
            for a, b in zip(triangle, np.roll(triangle, 1, axis=0)):
                seams[tuple(a), tuple(b)] += 1
        assert all(
            count == 1 and seams[b, a] == 1 for (a, b), count in seams.items()
        ), path


def main():
    root = ET.parse(MOD / "Data/ArcadeCarpets.sbc")
    blocks = {
        b.findtext("Id/SubtypeId"): b for b in root.findall("CubeBlocks/Definition")
    }
    assert len(blocks) == len(root.findall("CubeBlocks/Definition")) == 144
    assert {p.stem for p in (MOD / "Models/ArcadeCarpets").glob("*.mwm")} == set(blocks)
    icons = list((MOD / "Textures/ArcadeCarpets").glob("ArcadeCarpets*.dds"))
    assert {p.stem for p in icons} == {
        b.findtext("BlockPairName") for b in blocks.values()
    }
    for path in icons:
        icon, *mips = levels(path, 128)
        assert len(mips) == 7 and icon[0, 0, 3] < 5 and icon[64, 64, 3] > 250, path
    groups = root.findall("BlockVariantGroups/BlockVariantGroup")
    assert len(groups) == 22
    assert sorted(
        b.get("Subtype") for g in groups for b in g.findall("Blocks/Block")
    ) == sorted(blocks)
    categories = root.findall("CategoryClasses/Category")
    assert len(categories) == len({c.findtext("Name") for c in categories}) == 12
    by_group = {
        g.find("Id").get("Subtype"): [
            b.get("Subtype") for b in g.findall("Blocks/Block")
        ]
        for g in groups
    }
    overview, *shapes = sorted(categories, key=lambda c: c.findtext("Name"))
    assert (
        overview.findtext("Name") == "ArcadeCarpets"
        and overview.findtext("DisplayName") == "Arcade Carpets"
    )
    assert overview.findtext("StrictSearch") == "true"
    assert sorted(s.text for s in overview.findall("ItemIds/string")) == sorted(
        "CubeBlock/" + k for variants in by_group.values() for k in variants[:2]
    )
    for category in shapes:
        assert category.findtext("DisplayName").startswith("   ")
        name = category.findtext("Name")
        assert name == category.findtext("Id/SubtypeId")
        kind = name.removeprefix("ArcadeCarpets")
        members = []
        for pattern in ("Bowling", "Laser"):
            variants = by_group[f"ArcadeCarpets{pattern}{kind}Group"]
            assert variants[0].endswith("Large")
            assert all(k.startswith(f"ArcadeCarpets{pattern}{kind}") for k in variants)
            assert [k[:-5] for k in variants if k.endswith("Large")] == [
                k[:-5] for k in variants if k.endswith("Small")
            ]
            members.extend("CubeBlock/" + k for k in variants)
        assert sorted(s.text for s in category.findall("ItemIds/string")) == sorted(
            members
        )
    remaining = set(blocks)
    for block in blocks.values():
        assert block.findall("MountPoints/MountPoint")
        assert "Plate" not in block.findtext("DisplayName")
        for mount in block.findall("MountPoints/MountPoint"):
            w, d = (int(block.find("Size").get(k)) for k in "xz")
            side = mount.get("Side")
            limit = (
                (d, 1)
                if side in ("Left", "Right")
                else (w, d) if side in ("Top", "Bottom") else (w, 1)
            )
            for axis, maximum in zip("XY", limit):
                assert (
                    0
                    <= float(mount.get("Start" + axis))
                    < float(mount.get("End" + axis))
                    <= maximum
                )
    for pattern in ("Laser", "Bowling"):
        for suffix in ("_cm", "_add"):
            edges(pattern + suffix)
        for kind in (
            "Block",
            "HalfBlock",
            "Panel",
            "HalfPanel",
            "CenterPanel",
            "HalfCenterPanel",
        ):
            for w, d in ((1, 1), (3, 3)):
                for grid in ("Large", "Small"):
                    base = f"ArcadeCarpets{pattern}{kind}{w}x{d}"
                    remaining.remove(base + grid)
                    b = blocks[base + grid]
                    assert (
                        b.findtext("BlockPairName") == base
                        and b.findtext("CubeSize") == grid
                    )
                    verify(b, pattern, kind, w, d, grid)
    assert len(remaining) == 96
    for name in sorted(remaining):
        check_surface(blocks[name])
    for pattern in ("Laser", "Bowling"):
        for grid in ("Small", "Large"):
            for kind in ("Slope", "Stairs"):
                for d in (1, 2, 3):
                    assert f"ArcadeCarpets{pattern}{kind}1x{d}{grid}" in remaining
            assert (
                len(
                    [
                        n
                        for n in remaining
                        if pattern in n and n.endswith(grid) and "Panel" in n
                    ]
                )
                == 18
            )
    edges("Pile_ng")
    print(
        f"PASS: {len(blocks)} meshes and UV maps, 22 groups, 50 mip levels at four rotations"
    )


if __name__ == "__main__":
    main()
