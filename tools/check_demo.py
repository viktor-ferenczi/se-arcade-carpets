"""Check the committed world against the mod's block definitions."""

import xml.etree.ElementTree as ET
from demo import DEMO, ROOT, SECTOR, TYPE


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
    for (x, y, z), name in occupied.items():
        if y == 0:
            assert occupied[x, -1, z] == armor
        elif name != armor:
            assert (
                y == -1
                and "Panel" in name
                and occupied[18 if x > 0 else -18, -1, z] == armor
            )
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
        elif "Bottom" not in sides:
            assert block.find("BlockOrientation").get("Forward") == "Forward"
            assert ("Front" in sides and occupied.get((x, y, z - 1)) == armor) or (
                "Back" in sides and occupied.get((x, y, z + 1)) == armor
            ), name
    print(
        f"PASS {size}: {len(placed)} variants, {len(occupied)} unique cells, no overlaps, all pieces supported"
    )


def main():
    definitions = {
        b.findtext("Id/SubtypeId"): b
        for b in ET.parse(ROOT / "Mod/Data/ArcadeCarpets.sbc").findall(
            "CubeBlocks/Definition"
        )
    }
    checkpoint = ET.parse(DEMO / "Sandbox.sbc")
    config = ET.parse(DEMO / "Sandbox_config.sbc")
    assert checkpoint.find("Scenario").get("Subtype") == "EmptyWorld"
    for doc in (config, checkpoint):
        assert doc.findtext("Settings/GameMode") == "Creative"
        assert doc.findtext("Settings/OnlineMode") == "OFFLINE"
        assert [m.findtext("Name") for m in doc.findall("Mods/ModItem")] == [
            "Arcade Carpets"
        ]
        assert doc.findtext("Mods/ModItem/PublishedFileId") == "0"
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
    for grid in (large, small):
        check_grid(grid, definitions)
    for slots in checkpoint.findall(".//Slots"):
        items = [s.find("Data/DefinitionId").get("Subtype") for s in slots]
        assert (
            len(set(items)) == 9
            and set(items[:8]) <= definitions.keys()
            and items[8] == "LargeBlockArmorBlock"
        )
    print("PASS offline player, mod and toolbar")


if __name__ == "__main__":
    main()
