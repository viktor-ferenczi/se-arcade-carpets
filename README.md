# Arcade Carpets

Two original carpet prints for Space Engineers 1. Bowling has speckled rings and streamers. Laser has blue spirals and fluorescent stars.

![Bowling on the left and Laser on the right, with full blocks, half blocks and panels](docs/floors.png)

The Blender preview uses the shipped meshes and color maps. Each platform uses one 3×3 block. The steps show 1×1 half blocks and panels turned in different directions. The blue-gray paint and lighting are illustrative.

## Install and build

Subscribe to [Arcade Carpets on Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3865663058). For local development, copy the contents of `Mod` into an `Arcade Carpets` folder under your Space Engineers `Mods` directory. Enable it on the world, then search the G menu for **Arcade Carpets**. No scripts or other mods are required.

Select **Arcade Carpets** in the G menu to see all 22 Bowling and Laser groups. Drag a group to one toolbar slot and scroll to switch variants. The 11 indented categories below Arcade Carpets list each size or profile separately.

All dimensions are in grid cells. Both prints support large and small grids. Half blocks keep the full footprint and halve the height.

| Block or full panel | Half-panel coverage | Cells reserved for a half panel |
| --- | --- | --- |
| 1×1 | ½×1 | 1×1 |
| 3×3 | 1½×3 | 2×3 |

| Piece | Coverage | Carpet |
| --- | --- | --- |
| Block | One cell high | Top |
| Half block | Lower half of the cell | Top |
| Panel | 10 cm thick on large grid, 2 cm on small grid | Both faces and cut edges |
| Half panel | Half the listed width, full length | Both faces and cut edges |
| Center and half center panels | Same widths as the flat panels, mounted at mid-height | Both faces and cut edges |
| Slope | One cell high, 1×1, 1×2 or 1×3 | Incline |
| Stairs | One cell high, 1×1, 1×2 or 1×3 | Treads and risers |

![Bowling stairs, Laser slopes and a selection of curved and angled panels](docs/shapes.png)

Each print has 36 pieces on each grid. The 22 light armor panel shapes include four flat profiles, six side and quarter panels, eight sloped panels and four rounded panels. Each flat profile comes in two sizes. A single 3×3 panel can replace nine one-cell panels.

The sides and underside of each solid block use the game's paintable light armor panel material. Paint leaves the carpet colors intact. Each pattern repeats once per grid cell and lines up across quarter turns. Place matching prints at the same height.

A 3×3 half panel covers 1½×3 cells. SE reserves the full 2×3 bounding box, so another panel cannot occupy the unused half cell.

## Mounting and air pressure

Center panels attach along their edges. The large flat panels extend the vanilla mounting strips across their full length and width. A half panel that ends inside a cell has no mount on that cut. Stairs use the matching slope’s smooth collision surface.

Full blocks seal all six sides. Half blocks seal their base. Slopes and stairs seal their base and tall end. Flat panels seal each full cell they cover, and center panels seal from both directions without accepting attachments on their broad faces. The sloped and rounded panels follow the corresponding light armor pressure rules.

## Arcade Carpets Demo

Subscribe to [Arcade Carpets Demo on Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3865664690) or use the [demo save](Arcade%20Carpets%20Demo) in this repository. The world starts in offline Creative mode and loads the [Arcade Carpets mod](https://steamcommunity.com/sharedfiles/filedetails/?id=3865663058). Both platforms are static, with level decks and a 5 m gap between them. The small grid is closest to the starting position. Each 25×19 deck shows all 72 variants for its grid.

From spawn, Bowling is on the left in orange and Laser is on the right in cyan. The front rows show sloped, side and rounded panels. Center and half panels sit in the middle. At the back, the slopes lead to a single 3×3 block and the stairs lead to nine rotated 1×1 blocks. Fly under the panels along the outer edges to see both faces.

![Blender view of the large grid with matching Bowling and Laser displays](docs/demo.png)

The demo puts all 22 groups on three character toolbar pages. Bowling starts at slot 1 and Laser at slot 5. Slot 9 on page 1 holds light armor.

| Page | Bowling slots | Laser slots | Groups in order |
| --- | --- | --- | --- |
| 1 | 1–4 | 5–8 | Blocks, half blocks, panels, half panels |
| 2 | 1–4 | 5–8 | Center panels, half center panels, slopes, stairs |
| 3 | 1–3 | 5–7 | Side panels, sloped panels, round panels |

To generate a fresh demo without the published world ID, run `python3 tools/demo.py` with a new output directory. Run `python3 tools/check_demo.py` to check the committed save.

The Workshop descriptions for the [mod](SteamDescription.txt) and [demo world](SteamDemoDescription.txt) link to each other.

## Regenerate the mod on Linux

The game loads the files in `Mod` directly. Rebuilding reads the installed game’s armor and panel definitions. Set `SE_CONTENT` to the game’s `Content` folder for a nonstandard Steam installation. You also need Python 3.10 or later, NumPy, Pillow, ispc_texcomp, DejaVu Sans Bold and the same [Forma CLI revision](https://github.com/Maathony/forma-rust-blender-/tree/afa9ca56b33616542f741b6ebda256ad27cc92d1) used for Arcade Games.

```sh
python3 -m pip install numpy Pillow ispc_texcomp==1.0.1
cargo install --git https://github.com/Maathony/forma-rust-blender- --rev afa9ca56b33616542f741b6ebda256ad27cc92d1 --locked forma-cli
python3 tools/build.py
python3 tools/check.py
python3 tools/check_demo.py
python3 tools/check_mounts.py
bash tools/check_engine.sh
```

The generator exports boxes from Forma, builds the shaped panels and stairs in grid coordinates, then writes MWM files. It fits the Blender toolchain’s convex test cube to the rectangular pieces. The other hulls in `tools/Hulls` come from the geometry in `tools/shapes.py`. Only changes to those shapes need a separate run of `tools/hulls.py`, which takes a file-capable Linux Havok binding and the path to the game’s `Havok.dll`. The game supplies the armor textures.

The generator stores the prints and icons as BC7 DDS files with full mip chains. The pile normal and gloss map uses linear BC7. The other textures use sRGB. Each group of rotated and mirrored border blocks shares a BC7 palette, so matching edges decode to identical pixels.

The Python checks read the compiled models, block definitions, save and DDS files. They check materials, box collisions, panel seams, UVs and the decoded edges of every carpet mip level in four orientations. The engine check requires Mono and the game’s `Bin64` directory (override with `SE_BIN64`). It imports every model, resolves variant groups on both grids, checks category membership and tests each cell face with SE’s pressurization code.

Run `blender --background --factory-startup --python tools/preview.py` with Blender 5.3 for the floor preview. Append `-- --details` for the stair and panel preview.
