"""Write BC7 DDS mip levels with matching borders for rotated floor tiles."""

import ispc_texcomp as bc
import numpy as np

SETTINGS = bc.BC7EncSettings.from_profile("alpha_slow")
WEIGHTS = np.array([0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64])


def edge_blocks(pixels):
    # A shared mode 6 palette makes equal edge pixels decode identically even
    # when the other twelve pixels in each 4x4 block differ.
    colors = pixels.reshape(-1, 4).astype(float)
    centered = colors - colors.mean(axis=0)
    axis = np.linalg.eigh(centered.T @ centered)[1][:, -1]
    projection = centered @ axis
    ends = colors[[projection.argmin(), projection.argmax()]]
    # Zero p-bits keep the constant even alpha (metalness or gloss) exact.
    ends = np.clip(np.rint(ends / 2), 0, 127).astype(int)
    weights = WEIGHTS[:, None]
    palette = ((64 - weights) * ends[0] + weights * ends[1] + 16) // 32
    error = colors[:, None, :] - palette
    indices = np.argmin((error * error).sum(axis=2), axis=1).reshape(-1, 16)
    for row in indices:
        # Texel zero has only three index bits. Reverse both endpoints if needed.
        reverse = row[0] >= 8
        pair = ends[::-1] if reverse else ends
        if reverse:
            row = 15 - row
        bits = 1 << 6
        for i, value in enumerate(pair.T.flat):
            bits |= int(value) << (7 + 7 * i)
        bits |= int(row[0]) << 65
        for i, index in enumerate(row[1:]):
            bits |= int(index) << (68 + 4 * i)
        yield bits.to_bytes(16, "little")


def compress(rgba, tile):
    size = len(rgba)
    if size < 4:
        rgba = np.pad(rgba, ((0, 4 - size), (0, 4 - size), (0, 0)), mode="edge")
    n = len(rgba) // 4
    surface = bc.RGBASurface(rgba.tobytes(), len(rgba), len(rgba))
    data = bytearray(bc.compress_blocks_bc7(surface, SETTINGS))
    if tile:
        blocks = rgba.reshape(n, 4, n, 4, 4).transpose(0, 2, 1, 3, 4)
        for offset in range((n + 1) // 2):
            # Group each border block with its rotations and reflections.
            positions = sorted(
                {
                    pair
                    for k in (offset, n - 1 - offset)
                    for side in (0, n - 1)
                    for pair in ((k, side), (side, k))
                }
            )
            pixels = np.array([blocks[y, x] for y, x in positions])
            for (y, x), block in zip(positions, edge_blocks(pixels), strict=True):
                pos = (y * n + x) * 16
                data[pos : pos + 16] = block
    return data
