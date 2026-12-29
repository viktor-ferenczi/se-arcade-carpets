"""Check the committed world against the mod's block definitions."""

import xml.etree.ElementTree as ET
from demo import DEMO, DESCRIPTION, ROOT, SECTOR, TYPE


def check_grid(grid, definitions):
    size = grid.findtext("GridSizeEnum")
    armor = size + "BlockArmorBlock"
    occupied = {}
    placed = set()
    assert grid.findtext("IsStatic") == "true"
    for b in grid.find("CubeBlocks"):
        name = b.findtext("SubtypeName")
        x, y, z = (int(b.find("Min").get(k)) for k in "xyz")
        w = d = 1
        if name != armor:
            definition = definitions[name]
            assert definition.findtext("CubeSize") == size
            placed.add(name)
            w, d = (int(definition.find("Size").get(k)) for k in "xz")
            if b.find("BlockOrientation").get("Forward") in ("Left", "Right"):
                w, d = d, w
        for i in range(x, x + w):
            for j in range(z, z + d):
                key = (i, y, j)
                assert key not in occupied, (name, key, occupied.get(key))
                occupied[key] = name
    assert placed == {
        k for k, v in definitions.items() if v.findtext("CubeSize") == size
    }
    deck = {(x, z) for (x, y, z), name in occupied.items() if y == -1 and name == armor}
    assert deck == {(x, z) for x in range(-12, 13) for z in range(-9, 10)}
    for (x, y, z), name in occupied.items():
        if y == 0:
            assert occupied[x, -1, z] == armor
        elif name != armor:
            assert y == -1 and "Panel" in name
    for block in grid.find("CubeBlocks"):
        name = block.findtext("SubtypeName")
        if name == armor:
            continue
        x, y, z = (int(block.find("Min").get(k)) for k in "xyz")
        sides = {
            m.get("Side")
            for m in definitions[name].findall("MountPoints/MountPoint")
            if m.get("Enabled") != "false"
        }
        if y == -1:
            assert block.find("BlockOrientation").get("Forward") == "Forward"
            assert ("Left" if x > 0 else "Right") in sides, name
            width = int(definitions[name].find("Size").get("x"))
            assert (x - 1 if x > 0 else x + width, z) in deck, name
        elif "Bottom" not in sides:
            assert block.find("BlockOrientation").get("Forward") == "Forward"
            assert ("Front" in sides and occupied.get((x, y, z - 1)) == armor) or (
                "Back" in sides and occupied.get((x, y, z + 1)) == armor
            ), name
    pose = grid.find("PositionAndOrientation")
    assert float(pose.find("Forward").get("z")) == -1
    assert float(pose.find("Up").get("y")) == 1
    position = pose.find("Position")
    cell = 2.5 if size == "Large" else 0.5
    assert float(position.get("y")) - cell / 2 == -1.25
    center = float(position.get("z"))
    zs = [z for x, y, z in occupied]
    print(
        f"PASS {size}: {len(placed)} variants, {len(occupied)} unique cells, no overlaps, all pieces supported"
    )
    return center + (min(zs) - 0.5) * cell, center + (max(zs) + 0.5) * cell


def main():
    mod = ET.parse(ROOT / "Mod/Data/ArcadeCarpets.sbc")
    definitions = {
        b.findtext("Id/SubtypeId"): b for b in mod.findall("CubeBlocks/Definition")
    }
    checkpoint = ET.parse(DEMO / "Sandbox.sbc")
    config = ET.parse(DEMO / "Sandbox_config.sbc")
    assert checkpoint.find("Scenario").get("Subtype") == "EmptyWorld"
    for doc in (config, checkpoint):
        assert doc.findtext("Settings/GameMode") == "Creative"
        assert doc.findtext("Settings/OnlineMode") == "OFFLINE"
        assert doc.findtext("Settings/AutoSaveInMinutes") == "0"
        assert doc.findtext("Settings/StationVoxelSupport") == "false"
        (item,) = doc.findall("Mods/ModItem")
        assert item.get("FriendlyName") == "Arcade Carpets"
        assert item.findtext("Name") == "3865663058.sbm"
        assert item.findtext("PublishedFileId") == "3865663058"
        assert item.findtext("PublishedServiceName") == "Steam"
        assert item.findtext("IsDependency", "false") == "false"
    objects = ET.parse(DEMO / SECTOR).find("SectorObjects")
    pilot, large, small = objects
    assert pilot.get(TYPE) == "MyObjectBuilder_Character"
    assert (
        pilot.findtext("EntityId")
        == checkpoint.findtext("ControlledObject")
        == checkpoint.findtext("CameraEntity")
    )
    assert pilot.findtext("JetpackEnabled") == "true"
    assert {g.findtext("GridSizeEnum") for g in (large, small)} == {"Large", "Small"}
    assert checkpoint.findtext("Description") == DESCRIPTION
    assert (
        checkpoint.find("SpectatorPosition/Position").attrib
        == pilot.find("PositionAndOrientation/Position").attrib
    )
    bounds = {
        g.findtext("GridSizeEnum"): check_grid(g, definitions) for g in (large, small)
    }
    assert bounds["Small"][0] - bounds["Large"][1] == 5
    print("PASS static platforms with level decks and a 5 m gap")
    primary = {
        g.find("Blocks/Block").get("Subtype")
        for g in mod.findall("BlockVariantGroups/BlockVariantGroup")
    }
    toolbars = checkpoint.findall(".//Slots")
    assert len(toolbars) == 2
    layouts = []
    for slots in toolbars:
        items = {}
        for slot in slots:
            index = int(slot.findtext("Index"))
            assert 0 <= index < 27 and index not in items
            assert slot.find("Data").get(TYPE) == "MyObjectBuilder_ToolbarItemCubeBlock"
            item = slot.find("Data/DefinitionId")
            assert item.get("Type") == "MyObjectBuilder_CubeBlock"
            items[index] = item.get("Subtype")
        assert items.pop(8) == "LargeBlockArmorBlock"
        assert set(items.values()) == primary and len(items) == len(primary) == 22
        for index, name in items.items():
            assert ("Bowling" if index % 9 < 4 else "Laser") in name
        layouts.append(items)
    assert layouts[0] == layouts[1]
    print("PASS offline player, mod and 22 toolbar groups across three pages")


if __name__ == "__main__":
    main()
