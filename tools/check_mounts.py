"""Compare the released panel attachment rectangles to the installed game."""

from xml.etree import ElementTree as ET
import re
from check import MOD
from mounts import PANELS, references


def rectangles(block, rotate=False):
    result = []
    for mount in block.findall("MountPoints/MountPoint"):
        side = mount.get("Side")
        x, y, u, v = (float(mount.get(k)) for k in ("StartX", "StartY", "EndX", "EndY"))
        if rotate:
            # Convert the upright light panel to the mod's floor orientation.
            if side == "Front":
                x, y, u, v = 1 - y, x, 1 - v, u
            else:
                x, y, u, v = y, 1 - x, v, 1 - u
            side = {
                "Top": "Right",
                "Bottom": "Left",
                "Left": "Top",
                "Right": "Bottom",
            }.get(side, side)
        coords = tuple(
            round(t, 6) for t in (min(x, u), min(y, v), max(x, u), max(y, v))
        )
        result.append(
            (
                side,
                coords,
                mount.get("Enabled", "true"),
                mount.get("ExclusionMask", "0"),
                mount.get("PropertiesMask", "0"),
            )
        )
    return sorted(result)


def main():
    seen = set()
    for block in ET.parse(MOD / "Data/ArcadeCarpets.sbc").findall(
        "CubeBlocks/Definition"
    ):
        name = block.findtext("Id/SubtypeId")
        grid = block.findtext("CubeSize")
        key = re.sub("ArcadeCarpets(Bowling|Laser)|Large$|Small$", "", name)
        if "Panel" not in key:
            continue
        flat = key.endswith("1x1")
        if flat:
            target = grid + "Armor" + key[:-3] + "Light"
        elif "x" not in key:
            target = grid + PANELS[key.split("Panel")[1]]
        else:
            continue
        assert rectangles(block) == rectangles(references()[target], flat), name
        seen.add((name, target))
    assert len(seen) == 88 and len({target for _, target in seen}) == 44
    print(
        "PASS 88 panel mount sets match vanilla, including rotations, masks and disabled mounts"
    )


if __name__ == "__main__":
    main()
