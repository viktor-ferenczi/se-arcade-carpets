"""Build the offline carpet showroom from SE1's Empty World."""

import argparse
from shapes import PROFILES
from pathlib import Path
from shutil import copy2
from xml.etree import ElementTree as ET
from xml.etree.ElementTree import SubElement as add

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "Arcade Carpets Demo"
EMPTY = (
    Path.home()
    / ".steam/steam/steamapps/common/SpaceEngineers/Content/CustomWorlds/Empty World"
)
XSI = "http://www.w3.org/2001/XMLSchema-instance"
ET.register_namespace("xsi", XSI)
TYPE = f"{{{XSI}}}type"
PRINTS = ("Bowling", "Laser")
KINDS = ("Block", "HalfBlock", "Panel", "HalfPanel")
PLAYER = "76561198223054696"
WORKSHOP_ID = 3865663058
SECTOR = "SANDBOX_0_0_0_.sbs"


def fields(node, **values):
    for name, value in values.items():
        child = node.find(name)
        if child is None:
            child = add(node, name)
        child.text = str(value)


def pose(node, x, y, z, looking_down=False):
    node.clear()
    add(node, "Position", x=str(x), y=str(y), z=str(z))
    s, c = ("0.7313537", "0.6819984") if looking_down else ("0", "1")
    add(node, "Forward", x="0", y="-" + s, z="-" + c)
    add(node, "Up", x="0", y=c, z="-" + s)


def platform(entities, size, number, owner):
    grid = add(
        entities, "MyObjectBuilder_EntityBase", {TYPE: "MyObjectBuilder_CubeGrid"}
    )
    fields(
        grid,
        EntityId=815000000000001 + number,
        PersistentFlags="CastShadows InScene",
        GridSizeEnum=size,
        IsStatic="true",
        DisplayName="Arcade Carpets - " + size,
    )
    pose(add(grid, "PositionAndOrientation"), 0, 0, 72 if number else 0)
    blocks = add(grid, "CubeBlocks")

    def place(subtype, x, y, z, color, forward="Forward"):
        block = add(
            blocks, "MyObjectBuilder_CubeBlock", {TYPE: "MyObjectBuilder_CubeBlock"}
        )
        fields(block, SubtypeName=subtype)
        add(block, "Min", x=str(x), y=str(y), z=str(z))
        add(block, "BlockOrientation", Forward=forward, Up="Up")
        add(block, "ColorMaskHSV", x=str(color[0]), y=str(color[1]), z=str(color[2]))
        fields(block, BuiltBy=owner)

    slate = (0.61, -0.45, -0.39)
    colors = [(0.075, 0.12, 0.43), (0.52, 0.05, 0.38)]
    for x in range(-18, 19):
        for z in range(-23, 24):
            edge = abs(x) == 18 or abs(z) == 23
            color = colors[int(z > 0)] if edge else slate
            if z == 0:
                color = (0, -0.8, 0.22)
            place(size + "BlockArmorBlock", x, -1, z, color)

    for row, pattern in enumerate(PRINTS):
        z = -11 + 12 * row
        for col, kind in enumerate(KINDS):
            x = -17 + 9 * col

            def tile(w, d, i, j, orientation="Left"):
                subtype = f"ArcadeCarpets{pattern}{kind}{w}x{d}{size}"
                place(subtype, x + i, 0, z + j, slate, orientation)

            # Five-cell pieces fill an 11-cell run. The adjacent run turns
            # three pieces through 90 degrees to expose any change of phase.
            for w, j in [(1, 0), (2, 1), (3, 3), (5, 6)]:
                tile(w, 5, 0, j)
            tile(1, 1, 5, 0)
            tile(1, 2, 6, 0)
            tile(1, 3, 5, 1)
            tile(2, 3, 5, 2)
            tile(3, 3, 5, 4)
            tile(1, 3, 5, 7, "Forward")
            tile(2, 3, 6, 7, "Backward")
            tile(1, 3, 5, 10, "Right")
        # Center panels attach to vertical rails, not to the deck below.
        start = -22 if row == 0 else 13

        def rail(x, dz):
            place(size + "BlockArmorBlock", x, 0, start + dz, slate)

        for x, kind in [(-17, "CenterPanel"), (-5, "HalfCenterPanel")]:
            for dx in range(11):
                rail(x + dx, 0)
                rail(x + dx, 6)
            for dz, sizes in [
                (1, [(1, 5), (2, 5), (3, 5), (5, 5)]),
                (7, [(1, 3), (2, 3), (3, 3), (1, 1), (1, 2), (2, 2)]),
            ]:
                offset = 0
                for w, d in sizes:
                    place(
                        f"ArcadeCarpets{pattern}{kind}{w}x{d}{size}",
                        x + offset,
                        0,
                        start + dz,
                        slate,
                    )
                    offset += w
        profiles = [kind + key for kind, group in PROFILES.items() for key in group]
        for i, profile in enumerate(profiles):
            x = 7 + i % 9
            dz = (i // 9) * 2
            place(f"ArcadeCarpets{pattern}{profile}{size}", x, 0, start + dz, slate)
            if profile.endswith("Inside"):
                rail(x, dz + 1)
        for col, kind in enumerate(("Slope", "Stairs")):
            for run in (1, 2, 3):
                x = 7 + 3 * col + run - 1
                place(
                    f"ArcadeCarpets{pattern}{kind}1x{run}{size}", x, 0, start + 6, slate
                )
                place(f"ArcadeCarpets{pattern}Block1x1{size}", x, 0, start + 5, slate)
        for x, kind in [(14, "Panel"), (16, "HalfPanel")]:
            place(f"ArcadeCarpets{pattern}{kind}2x2{size}", x, 0, start + 6, slate)

        # Attach the panels to the deck edges so players can fly underneath.
        for x in (-21, 19):
            place(f"ArcadeCarpets{pattern}Panel3x3{size}", x, -1, z + 4, slate)


def save(root, path):
    root.set("xmlns:xsd", "http://www.w3.org/2001/XMLSchema")
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def build(template, output):
    checkpoint = ET.parse(template / "Sandbox.sbc").getroot()
    sector = ET.parse(template / SECTOR).getroot()
    entities = sector.find("SectorObjects")
    pilot = next(e for e in entities if e.get(TYPE) == "MyObjectBuilder_Character")
    entities.clear()
    entities.append(pilot)
    pose(pilot.find("PositionAndOrientation"), 0, 95, 98, True)
    pose(checkpoint.find("SpectatorPosition"), 0, 95, 98, True)
    controlled = pilot.findtext("EntityId")
    owner = checkpoint.findtext("AllPlayersData/dictionary/item/Value/IdentityId")
    assert owner and controlled
    fields(
        checkpoint,
        SessionName=DEMO.name,
        WorldId="f1d08984-6595-4afe-872a-b6ab2b22ba23",
        CameraController="Entity",
        CameraEntity=controlled,
        ControlledObject=controlled,
        Description="Small grid in front, large grid behind. Orange marks Bowling and cyan marks Laser. Look along the outer rows for stairs, slopes, centered and curved panels. Fly under the side panels to see their backs.",
    )
    for key in checkpoint.findall("ControlledEntities/dictionary/item/Key"):
        key.text = controlled
    for client in checkpoint.findall(".//ClientId"):
        client.text = PLAYER
    fields(pilot, DisplayName="Viktor")
    for node in checkpoint.findall(".//IdentityId/.."):
        if node.findtext("IdentityId") == owner:
            fields(node, DisplayName="Viktor")
    groups = ET.parse(ROOT / "Mod/Data/ArcadeCarpets.sbc").findall(
        "BlockVariantGroups/BlockVariantGroup"
    )
    primary = {
        g.find("Id").get("Subtype"): g.find("Blocks/Block").get("Subtype")
        for g in groups
    }
    pages = [
        KINDS,
        ("CenterPanel", "HalfCenterPanel", "Slope", "Stairs"),
        tuple(PROFILES),
    ]
    equipment = {}
    for page, kinds in enumerate(pages):
        for row, pattern in enumerate(PRINTS):
            for col, kind in enumerate(kinds):
                equipment[9 * page + 4 * row + col] = primary[
                    f"ArcadeCarpets{pattern}{kind}Group"
                ]
    equipment[8] = "LargeBlockArmorBlock"
    for slots in checkpoint.findall(".//Slots"):
        slots.clear()
        for index, name in sorted(equipment.items()):
            slot = add(slots, "Slot")
            fields(slot, Index=index, Item="")
            data = add(slot, "Data", {TYPE: "MyObjectBuilder_ToolbarItemCubeBlock"})
            add(data, "DefinitionId", Type="MyObjectBuilder_CubeBlock", Subtype=name)
    settings = checkpoint.find("Settings")
    fields(
        settings,
        GameMode="Creative",
        OnlineMode="OFFLINE",
        EnableSpectator="true",
        StationVoxelSupport="false",
        AutoSaveInMinutes=0,
        ProceduralDensity=0,
        EnableSunRotation="false",
        EnableEncounters="false",
        EnableCargoShips="false",
        EnableEconomy="false",
        EnableResearch="false",
    )
    mods = checkpoint.find("Mods")
    mods.clear()
    fields(
        add(mods, "ModItem", FriendlyName="Arcade Carpets"),
        Name=f"{WORKSHOP_ID}.sbm",
        PublishedFileId=WORKSHOP_ID,
        PublishedServiceName="Steam",
        IsDependency="false",
    )
    config = ET.Element("MyObjectBuilder_WorldConfiguration")
    config.extend([settings, mods])
    for number, size in enumerate(("Large", "Small")):
        platform(entities, size, number, owner)
    output.mkdir()
    save(checkpoint, output / "Sandbox.sbc")
    save(config, output / "Sandbox_config.sbc")
    save(sector, output / SECTOR)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New save folder")
    parser.add_argument("--template", type=Path, default=EMPTY)
    args = parser.parse_args()
    build(args.template, args.output)
    copy2(DEMO / "thumb.jpg", args.output / "thumb.jpg")
