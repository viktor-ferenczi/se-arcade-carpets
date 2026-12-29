from math import ceil
from xml.etree import ElementTree as ET
from xml.etree.ElementTree import SubElement as add
import model
import hulls
from shapes import PROFILES, shape
from mounts import mounts
import re
from prints import ROOT, textures, icon

SIZES = [(1, 1), (1, 2), (1, 3), (2, 3), (3, 3), (1, 5), (2, 5), (3, 5), (5, 5)]
PANEL_SIZES = SIZES[:3] + [(2, 2)] + SIZES[3:]
KINDS = {
    "Block": 1,
    "HalfBlock": 0.5,
    "Panel": 0.04,
    "HalfPanel": 0.04,
    "CenterPanel": 0.04,
    "HalfCenterPanel": 0.04,
    "Slope": 0.5,
    "Stairs": 0.5,
    **dict.fromkeys(PROFILES, 0.04),
}


def piece_options(kind):
    if kind in PROFILES:
        for profile, label in PROFILES[kind].items():
            yield profile, label, 1, 1
        return
    sizes = (
        SIZES[:3]
        if kind in ("Slope", "Stairs")
        else PANEL_SIZES if "Panel" in kind else SIZES
    )
    for w, d in sizes:
        label = f"{w}x{d}"
        yield label, label, w, d


MOD = ROOT / "Mod"


def block(blocks, key, base, title, grid, width, height, depth, kind, profile):
    node = add(blocks, "Definition")
    ident = add(node, "Id")
    add(ident, "TypeId").text = "CubeBlock"
    add(ident, "SubtypeId").text = key
    add(node, "DisplayName").text = title
    add(node, "Icon").text = f"Textures\\ArcadeCarpets\\{base}.dds"
    add(node, "CubeSize").text = grid
    add(node, "BlockTopology").text = "TriangleMesh"
    add(node, "Size", x=str(ceil(width)), y="1", z=str(depth))
    add(node, "ModelOffset", x="0", y="0", z="0")
    add(node, "Model").text = f"Models\\ArcadeCarpets\\{key}.mwm"
    add(node, "UsesDeformation").text = "false"
    cost = ceil(
        width * depth * (max(5, height * 25) if grid == "Large" else max(1, height))
    )
    components = add(node, "Components")
    add(components, "Component", Subtype="SteelPlate", Count=str(cost))
    add(node, "CriticalComponent", Subtype="SteelPlate", Index="0")
    mounts(node, grid, kind, profile, width, depth)
    add(node, "BlockPairName").text = base
    add(node, "BuildTimeSeconds").text = str(max(1, ceil(cost / 3)))
    add(node, "PCU").text = "1"


def category(categories, name, title, strict=False):
    node = add(
        categories,
        "Category",
        {"xsi:type": "MyObjectBuilder_GuiBlockCategoryDefinition"},
    )
    ident = add(node, "Id")
    add(ident, "TypeId").text = "GuiBlockCategoryDefinition"
    add(ident, "SubtypeId").text = name
    add(node, "Name").text = name
    add(node, "DisplayName").text = title
    if strict:
        add(node, "StrictSearch").text = "true"
    return add(node, "ItemIds")


def main():
    (MOD / "Data").mkdir(parents=True, exist_ok=True)
    models = MOD / "Models/ArcadeCarpets"
    models.mkdir(parents=True, exist_ok=True)
    (MOD / "Textures/ArcadeCarpets").mkdir(parents=True, exist_ok=True)
    prints = textures()
    root = ET.Element(
        "Definitions", {"xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance"}
    )
    blocks = add(root, "CubeBlocks")
    variants = add(root, "BlockVariantGroups")
    categories = add(root, "CategoryClasses")
    overview = category(categories, "ArcadeCarpets", "Arcade Carpets", strict=True)
    for kind, height in KINDS.items():
        options = list(piece_options(kind))
        piece = re.sub(r"(?<!^)([A-Z])", r" \1", kind)
        # SE sorts by Name. Vanilla uses three spaces for the rows under Character Items.
        items = category(
            categories,
            "ArcadeCarpets" + kind,
            "   " + piece + ("" if piece.endswith("s") else "s"),
        )
        groups = {}
        for pattern in prints:
            group = add(variants, "BlockVariantGroup")
            group_id = "ArcadeCarpets" + pattern + kind
            add(
                group,
                "Id",
                Type="MyObjectBuilder_BlockVariantGroup",
                Subtype=group_id + "Group",
            )
            add(group, "Icon").text = (
                f"Textures\\ArcadeCarpets\\{group_id}{options[0][0]}.dds"
            )
            title = "Arcade Carpets - " + pattern + " " + piece
            add(group, "DisplayName").text = title
            groups[pattern] = (title, add(group, "Blocks"))
        for profile, label, w, d in options:
            width = w / 2 if kind in ("HalfPanel", "HalfCenterPanel") else w
            for grid, cell in [("Large", 2.5), ("Small", 0.5)]:
                solid = None
                if kind in PROFILES or kind in ("Slope", "Stairs"):
                    solid = shape(kind, profile, d, grid == "Small")
                    hkt = (
                        hulls.OUT / (hulls.key(kind, profile, d, grid) + ".hkt")
                    ).read_bytes()
                else:
                    faces = model.box(
                        width, height, d, cell, ceil(width), "Center" in kind
                    )
                for pattern, (title, group_blocks) in groups.items():
                    base = f"ArcadeCarpets{pattern}{kind}{profile}"
                    key = base + grid
                    if grid == "Large":
                        icon(prints[pattern], base, piece, label)
                    path = models / (key + ".mwm")
                    if solid is None:
                        model.write(path, faces, cell, pattern, "Panel" in kind)
                    else:
                        model.surface(path, solid, d, cell, pattern, hkt)
                    block(
                        blocks,
                        key,
                        base,
                        f"{title} {label}",
                        grid,
                        width,
                        height,
                        d,
                        kind,
                        profile,
                    )
                    add(
                        group_blocks,
                        "Block",
                        Type="MyObjectBuilder_CubeBlock",
                        Subtype=key,
                    )
                    add(items, "string").text = "CubeBlock/" + key
                    if profile == options[0][0]:
                        add(overview, "string").text = "CubeBlock/" + key
    ET.indent(root)
    ET.ElementTree(root).write(
        MOD / "Data/ArcadeCarpets.sbc", encoding="utf-8", xml_declaration=True
    )


if __name__ == "__main__":
    main()
