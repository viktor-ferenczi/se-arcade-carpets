from math import ceil
from xml.etree import ElementTree as ET
from xml.etree.ElementTree import SubElement as add
import model
from prints import ROOT, textures, icon

SIZES = [(1, 1), (1, 2), (1, 3), (2, 3), (3, 3), (1, 5), (2, 5), (3, 5), (5, 5)]
KINDS = {"Block": 1, "HalfBlock": 0.5, "Panel": 0.04, "HalfPanel": 0.04}
MOD = ROOT / "Mod"


def mounts(node, width, height, depth):
    points = add(node, "MountPoints")

    def side(name, x, y, start=0):
        add(
            points,
            "MountPoint",
            Side=name,
            StartX=str(start),
            StartY="0",
            EndX=str(start + x),
            EndY=str(y),
        )

    side("Bottom", width, depth)
    if height == 1:
        side("Top", width, depth)
    side("Left", depth, height)
    if width == ceil(width):
        side("Right", depth, height)
    side("Back", width, height)
    side("Front", width, height, ceil(width) - width)


def block(blocks, key, base, title, grid, width, height, depth):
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
    mounts(node, width, height, depth)
    add(node, "BlockPairName").text = base
    add(node, "BuildTimeSeconds").text = str(max(1, ceil(cost / 3)))
    add(node, "PCU").text = "1"
    add(node, "IsAirTight").text = str(height == 1).lower()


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
    category = add(
        add(root, "CategoryClasses"),
        "Category",
        {"xsi:type": "MyObjectBuilder_GuiBlockCategoryDefinition"},
    )
    ident = add(category, "Id")
    add(ident, "TypeId").text = "GuiBlockCategoryDefinition"
    add(ident, "SubtypeId").text = "ArcadeCarpets"
    add(category, "DisplayName").text = "Arcade Carpets"
    add(category, "Name").text = "ArcadeCarpets"
    items = add(category, "ItemIds")
    for kind, height in KINDS.items():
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
            add(group, "Icon").text = f"Textures\\ArcadeCarpets\\{group_id}1x1.dds"
            title = "Arcade Carpets - " + pattern + " " + kind.replace("Half", "Half ")
            add(group, "DisplayName").text = title
            groups[pattern] = (title, add(group, "Blocks"))
        for w, d in SIZES:
            width = w / 2 if kind == "HalfPanel" else w
            for grid, cell in [("Large", 2.5), ("Small", 0.5)]:
                faces = model.box(width, height, d, cell, ceil(width))
                for pattern, (title, group_blocks) in groups.items():
                    base = f"ArcadeCarpets{pattern}{kind}{w}x{d}"
                    key = base + grid
                    if grid == "Large":
                        icon(prints[pattern], base, kind, w, d)
                    model.write(
                        models / (key + ".mwm"), faces, cell, pattern, "Panel" in kind
                    )
                    block(blocks, key, base, f"{title} {w}x{d}", grid, width, height, d)
                    add(
                        group_blocks,
                        "Block",
                        Type="MyObjectBuilder_CubeBlock",
                        Subtype=key,
                    )
                    add(items, "string").text = "CubeBlock/" + key
    ET.indent(root)
    ET.ElementTree(root).write(
        MOD / "Data/ArcadeCarpets.sbc", encoding="utf-8", xml_declaration=True
    )


if __name__ == "__main__":
    main()
