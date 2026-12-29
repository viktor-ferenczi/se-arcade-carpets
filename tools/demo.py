"""Build the offline carpet showroom from SE1's Empty World."""

import argparse
from pathlib import Path
from shutil import copy2
from xml.etree import ElementTree as ET
from xml.etree.ElementTree import SubElement as add

from mounts import CONTENT
from shapes import PROFILES

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "Arcade Carpets Demo"
EMPTY = CONTENT / "CustomWorlds/Empty World"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
ET.register_namespace("xsi", XSI)
TYPE = f"{{{XSI}}}type"
PRINTS = ("Bowling", "Laser")
KINDS = ("Block", "HalfBlock", "Panel", "HalfPanel")
PLAYER = "76561198223054696"
WORKSHOP_ID = 3865663058
SECTOR = "SANDBOX_0_0_0_.sbs"
HALF_WIDTH = 12
HALF_DEPTH = 9
SMALL_Z = (HALF_DEPTH + 0.5) * (2.5 + 0.5) + 5
SPAWN = (0, 46, 50)
DESCRIPTION = (
    "Two static platforms, small grid in front. Bowling is on the left in orange, Laser on the right in cyan. "
    "Fly under the side panels, then try the slopes and stairs at the back."
)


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
    # Align deck surfaces and leave two large cells of open space between them.
    small = size == "Small"
    pose(
        add(grid, "PositionAndOrientation"),
        0,
        -1 if small else 0,
        SMALL_Z if small else 0,
    )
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
    armor = size + "BlockArmorBlock"
    for x in range(-HALF_WIDTH, HALF_WIDTH + 1):
        for z in range(-HALF_DEPTH, HALF_DEPTH + 1):
            edge = abs(x) == HALF_WIDTH or abs(z) == HALF_DEPTH
            color = colors[int(x > 0)] if edge else slate
            if x == 0:
                color = (0, -0.8, 0.22)
            place(armor, x, -1, z, color)

    for bay, pattern in enumerate(PRINTS):
        left = 1 if bay else 1 - HALF_WIDTH

        def show(piece, dx, z, forward="Forward"):
            place(
                f"ArcadeCarpets{pattern}{piece}{size}", left + dx, 0, z, slate, forward
            )

        # Compare a single landing with nine rotated tiles at the same height.
        show("Block3x3", 0, -8)
        turns = ("Forward", "Right", "Backward", "Left")
        for i in range(3):
            for j in range(3):
                show("Block1x1", 4 + i, -8 + j, turns[(i + j) % 4])
            show(f"Slope1x{i + 1}", i, -5)
            show(f"Stairs1x{i + 1}", 4 + i, -5)
        show("HalfBlock3x3", 8, -8)
        show("HalfBlock1x1", 9, -4)

        # Center panels need edge support even over a solid deck.
        for dx in range(9):
            place(armor, left + dx, 0, -1, slate)
        show("CenterPanel3x3", 0, 0)
        show("CenterPanel1x1", 4, 0)
        show("HalfCenterPanel3x3", 6, 0)
        show("HalfCenterPanel1x1", 8, 0)
        show("HalfPanel3x3", 9, 0)
        show("HalfPanel1x1", 8, 2)

        for dx, profile in zip((1, 4, 6, 9), PROFILES["RoundPanel"], strict=True):
            show(
                "RoundPanel" + profile,
                dx,
                4,
                "Left" if profile == "Face" else "Forward",
            )
        for dx, profile in zip(range(0, 11, 2), PROFILES["SidePanel"], strict=True):
            show(
                "SidePanel" + profile,
                dx,
                6,
                (
                    "Forward"
                    if profile == "Quarter"
                    else "Left" if profile.endswith("Left") else "Right"
                ),
            )
        for dx, profile in zip(
            (0, 1, 3, 4, 6, 7, 9, 10), PROFILES["SlopedPanel"], strict=True
        ):
            show("SlopedPanel" + profile, dx, 8, "Backward")

        # Leave both faces of each full-width panel accessible from space.
        for span, z in ((3, -2), (1, 2)):
            x = HALF_WIDTH + 1 if bay else -HALF_WIDTH - span
            place(f"ArcadeCarpets{pattern}Panel{span}x{span}{size}", x, -1, z, slate)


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
    pose(pilot.find("PositionAndOrientation"), *SPAWN, looking_down=True)
    pose(checkpoint.find("SpectatorPosition"), *SPAWN, looking_down=True)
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
        Description=DESCRIPTION,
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
