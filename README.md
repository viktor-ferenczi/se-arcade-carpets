# Arcade Carpets

Two original carpet prints for Space Engineers 1. Bowling has speckled rings and streamers. Laser has blue spirals and fluorescent stars.

![Bowling on the left and Laser on the right, with full blocks, half blocks and panels](docs/floors.png)

The Blender preview uses the shipped meshes and color maps. Each top platform joins a 2×3 block to a 1×3 block turned 180°. The steps are 1×3 half blocks and panels turned 90°. The blue-gray paint and lighting are illustrative.

## Install and build

Copy the contents of `Mod` into an `Arcade Carpets` folder under your Space Engineers `Mods` directory. Enable it on the world, then search the G menu for **Arcade Carpets**. No scripts or other mods are required.

All dimensions are in grid cells. Both prints support large and small grids. Half blocks keep the full footprint and halve the height.

| Block or full panel | Half-panel coverage | Cells reserved for a half panel |
| --- | --- | --- |
| 1×1 | ½×1 | 1×1 |
| 1×2 | ½×2 | 1×2 |
| 1×3 | ½×3 | 1×3 |
| 2×3 | 1×3 | 1×3 |
| 3×3 | 1½×3 | 2×3 |
| 1×5 | ½×5 | 1×5 |
| 2×5 | 1×5 | 1×5 |
| 3×5 | 1½×5 | 2×5 |
| 5×5 | 2½×5 | 3×5 |

| Piece | Coverage | Carpet |
| --- | --- | --- |
| Block | One cell high | Top |
| Half block | Lower half of the cell | Top |
| Panel | 10 cm thick on large grid, 2 cm on small grid | Both faces and cut edges |
| Half panel | Half the listed width, full length | Both faces and cut edges |

The sides and underside of each solid block use the game's paintable light armor panel material. Paint leaves the carpet colors intact. Each pattern repeats once per grid cell and lines up across quarter turns. Place matching prints at the same height.

A 3×5 half panel covers 1½×5 cells. SE reserves the full 2×5 bounding box, so another panel cannot occupy the unused half cell. A 2×3 or 2×5 half panel has the same footprint as a 1×3 or 1×5 panel.

## Arcade Carpets Demo

The [demo save](Arcade%20Carpets%20Demo) starts in offline Creative mode. It uses the local mod named `Arcade Carpets`. The two platforms show all nine sizes of each piece on both grids. The panels at the edges let you inspect both faces from space.

![Blender preview of the large and small platforms](Arcade%20Carpets%20Demo/thumb.jpg)

To rebuild from the installed Empty World, run `python3 tools/demo.py` with a new output directory. Run `python3 tools/check_demo.py` to check the committed save.

Before publishing the world, switch its local mod dependency to the published Arcade Carpets Workshop item. Fill in the links in [SteamDescription.txt](SteamDescription.txt) and [SteamDemoDescription.txt](SteamDemoDescription.txt) when both items are online.

## Regenerate the mod on Linux

The game loads the files in `Mod` directly. Rebuilding requires Python 3, NumPy, Pillow, DejaVu Sans Bold and the same [Forma CLI revision](https://github.com/Maathony/forma-rust-blender-/tree/afa9ca56b33616542f741b6ebda256ad27cc92d1) used for Arcade Games.

```sh
cargo install --git https://github.com/Maathony/forma-rust-blender- --rev afa9ca56b33616542f741b6ebda256ad27cc92d1 --locked forma-cli
python3 tools/build.py
python3 tools/check.py
```

The generator exports boxes from Forma, assigns UVs and materials per face, and writes MWM files. It fits the convex hull from the local Blender toolchain's test cube (`tools/SEToolchainCube.hkt`) to each mesh in meters. The vanilla armor maps load from the game.

The checks read the compiled models, block definitions and DDS files. They compare collision vertices to visible corners, verify the face materials and grid coordinates, and compare the edges of every mip level in all four orientations. To reproduce the preview, run `blender --background --factory-startup --python tools/preview.py` with Blender 5.3.
