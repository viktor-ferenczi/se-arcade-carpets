"""Read attachment rules from the installed SE1 definitions in grid units."""

from functools import cache
from math import ceil
import os
from pathlib import Path
from xml.etree import ElementTree as ET

CONTENT = Path(
    os.environ.get(
        "SE_CONTENT",
        Path.home() / ".steam/steam/steamapps/common/SpaceEngineers/Content",
    )
)

PANELS = {
    "Quarter": "ArmorQuarterPanelLight",
    "SlopedSide": "ArmorSlopedSidePanelLight",
    "SideBase": "Armor2x1SlopedSideBasePanelLight",
    "SideTip": "Armor2x1SlopedSideTipPanelLight",
    "SideBaseLeft": "Armor2x1SlopedSideBasePanelLightInv",
    "SideTipLeft": "Armor2x1SlopedSideTipPanelLightInv",
    "Diagonal": "ArmorSlopedPanelLight",
    "Base": "Armor2x1SlopedPanelLight",
    "Tip": "Armor2x1SlopedPanelTipLight",
    "HalfDiagonal": "ArmorHalfSlopedPanelLight",
    "HalfBaseRight": "Armor2x1HalfSlopedPanelLightRight",
    "HalfTipRight": "Armor2x1HalfSlopedTipPanelLightRight",
    "HalfBaseLeft": "Armor2x1HalfSlopedPanelLightLeft",
    "HalfTipLeft": "Armor2x1HalfSlopedTipPanelLightLeft",
    "Curve": "RoundArmorPanelLight",
    "Corner": "RoundArmorPanelCornerLight",
    "Face": "RoundArmorPanelFaceLight",
    "Inside": "RoundArmorPanelInvertedCornerLight",
}


@cache
def references():
    return {
        b.findtext("Id/SubtypeId"): b
        for filename in ("CubeBlocks_Armor", "CubeBlocks_ArmorPanels")
        for b in ET.parse(CONTENT / "Data/CubeBlocks" / (filename + ".sbc")).findall(
            "CubeBlocks/Definition"
        )
    }


def mounts(node, grid, kind, profile, width, depth):
    points = ET.SubElement(node, "MountPoints")

    def side(name, x, y, u, v, **flags):
        values = dict(
            zip(
                ("StartX", "StartY", "EndX", "EndY"),
                map(lambda a: f"{a:g}", (min(x, u), min(y, v), max(x, u), max(y, v))),
            )
        )
        ET.SubElement(points, "MountPoint", Side=name, **values, **flags)

    if profile in PANELS:
        vanilla = references()[grid + PANELS[profile]]
        for m in vanilla.findall("MountPoints/MountPoint"):
            attr = m.attrib.copy()
            name = attr.pop("Side")
            rect = [float(attr.pop(k)) for k in ("StartX", "StartY", "EndX", "EndY")]
            side(name, *rect, **attr)
        if vanilla.findtext("IsAirTight") == "true":
            ET.SubElement(node, "IsAirTight").text = "true"
        return

    if kind in ("Stairs", "Slope"):
        for m in references()[grid + "BlockArmorSlope"].findall(
            "MountPoints/MountPoint"
        ):
            name = m.get("Side")
            sx = depth if name in ("Left", "Right") else 1
            sy = depth if name == "Bottom" else 1
            flags = {}
            if sx > 1:
                # The stretched upper side strip spans a cell but the wedge does not.
                flags = dict(PressurizedWhenOpen="false", PressurizedWhenClosed="false")
            side(
                name,
                float(m.get("StartX")) * sx,
                float(m.get("StartY")) * sy,
                float(m.get("EndX")) * sx,
                float(m.get("EndY")) * sy,
                **flags,
            )
        return

    center = "Center" in kind
    panel = "Panel" in kind
    if panel:
        # Vanilla's +X panel becomes a floor. Rotate -90 degrees around Z.
        half = "Half" if width != ceil(width) else ""
        source = references()[
            grid + "Armor" + half + ("Center" if center else "") + "PanelLight"
        ]
        strip = source.find("MountPoints/MountPoint[@Side='Back']")
        low, high = 1 - float(strip.get("EndX")), 1 - float(strip.get("StartX"))
    else:
        low = 0
        source = references()[
            "LargeHalfArmorBlock" if grid == "Large" else "HalfArmorBlock"
        ]
        high = (
            1
            if kind == "Block"
            else float(
                source.find("MountPoints/MountPoint[@Side='Bottom']").get("EndY")
            )
        )

    if not center:
        side("Bottom", 0, 0, width, depth)
    if kind == "Block":
        side("Top", 0, 0, width, depth)
        ET.SubElement(node, "IsAirTight").text = "true"
    if center and width >= 1:
        # SE considers disabled faces for pressure but ignores them for placement.
        for name in ("Top", "Bottom"):
            side(name, 0, 0, width, depth, Enabled="false")
    side("Left", 0, low, depth, high)
    if width == ceil(width):
        side("Right", 0, low, depth, high)
    side("Back", 0, low, width, high)
    side("Front", ceil(width) - width, low, ceil(width), high)
