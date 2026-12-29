"""Generate periodic carpet dyes, pile and G-menu icons."""

from pathlib import Path
from math import cos, sin, pi
from struct import pack
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from bc7 import compress

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Mod/Textures/ArcadeCarpets"
PRINTS = ("Laser", "Bowling")
N = 512
NAVY = "#06051b"
BLUE = "#1823be"
PURPLE = "#7823d4"
PINK = "#fc1553"
GREEN = "#36fb26"
YELLOW = "#ffcd27"
ORANGE = "#ff5815"
CYAN = "#12b8fc"


def star(draw, x, y, r, n, angle, *colors):
    for j, color in enumerate(colors):
        pts = []
        for i in range(2 * n):
            a = angle + i * pi / n
            d = r * (1 - 0.23 * j) * (0.39 if i % 2 else 1)
            pts.append((x + d * cos(a), y + d * sin(a)))
        draw.polygon(pts, color)


def dye(name):
    canvas = Image.new("RGB", (N, N), NAVY)
    d = ImageDraw.Draw(canvas)
    laser = name == "Laser"
    if laser:
        for x, y, r, turn in [
            (141, 155, 122, 1),
            (375, 124, 99, -1),
            (259, 277, 125, -1),
            (117, 387, 101, 1),
            (383, 373, 105, 1),
        ]:
            p = []
            for t in np.linspace(0, 1, 300):
                a = t * turn * 10.4 + x
                p.append((x + r * t * cos(a), y + r * t * sin(a)))
            d.line(p, BLUE, 21, joint="curve")
        for x, y, r, n, a, c in [
            (108, 90, 77, 6, 0.35, (CYAN, YELLOW, PINK)),
            (311, 71, 55, 5, -0.4, (GREEN, BLUE)),
            (418, 189, 74, 7, 0.2, (PURPLE, PINK, GREEN)),
            (189, 211, 42, 5, 0.3, (YELLOW, ORANGE)),
            (209, 341, 113, 6, 0.8, (PURPLE, BLUE, PINK)),
            (376, 355, 85, 5, -0.24, (GREEN, NAVY)),
            (77, 277, 40, 5, -0.4, (GREEN, CYAN)),
            (304, 235, 62, 6, -0.2, (PINK, ORANGE)),
            (95, 431, 50, 5, 0.52, (PINK, YELLOW, BLUE)),
            (412, 441, 40, 6, 0, (CYAN, PURPLE)),
            (273, 447, 32, 5, 0, (YELLOW, PINK)),
            (447, 66, 34, 6, 0.1, (ORANGE, PINK)),
        ]:
            star(d, x, y, r, n, a, *c)
        rng = np.random.default_rng(42)
        for i in range(46):
            x, y = rng.integers(24, 487, 2)
            star(d, x, y, 8, 4, i * 0.13, [PINK, YELLOW, CYAN, GREEN][i % 4], NAVY)
    else:
        palette = [BLUE, PURPLE, "#c41644", "#282587", GREEN, "#5632d8", "#ff371b"]
        for i, (x, y, r, w) in enumerate(
            [
                (116, 112, 97, 32),
                (364, 151, 121, 39),
                (149, 363, 127, 45),
                (374, 392, 95, 34),
                (241, 231, 96, 24),
            ]
        ):
            for j in range(9):
                a = i * 53 + j * 40
                d.arc(
                    (x - r, y - r, x + r, y + r),
                    a,
                    a + 41,
                    palette[(i + j * 3) % len(palette)],
                    w,
                )
        for i, (x, y) in enumerate(
            [
                (89, 84),
                (230, 68),
                (429, 119),
                (155, 242),
                (355, 269),
                (87, 397),
                (300, 403),
                (439, 425),
            ]
        ):
            star(d, x, y, 35, 5, i * 1.1, [PINK, GREEN, CYAN, PURPLE][i % 4])
        for i, (x, y, angle) in enumerate(
            [
                (43, 156, 0.2),
                (211, 130, -0.48),
                (64, 281, 0.65),
                (243, 343, 0.3),
                (312, 205, 1.1),
            ]
        ):
            pts = []
            for j, t in enumerate(np.linspace(0, 5 * pi, 240)):
                u, v = 12 * t + 28 * sin(t), 31 * cos(t)
                pts.append(
                    (
                        x + u * cos(angle) - v * sin(angle),
                        y + u * sin(angle) + v * cos(angle),
                    )
                )
                if j:
                    d.line(
                        pts[-2:], [YELLOW, ORANGE, PINK, PURPLE][(j // 41 + i) % 4], 6
                    )
    # Quarter-turn invariant borders let a rotated tile meet any other side.
    for _ in range(4):
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, N - 1, 10), NAVY)
        for x in (0, 255.5, 511):
            for r, color, w in [(72, BLUE, 17), (39, PURPLE, 8)]:
                d.arc((x - r, -r, x + r, r), 0, 180, color, w)
        for x in (122, 389):
            star(d, x, 0, 29, 6, 0, *((PINK, YELLOW) if laser else (PURPLE, ORANGE)))
        canvas = canvas.transpose(Image.Transpose.ROTATE_90)
    # Four star quarters meet at each grid vertex. Edge centers join in pairs.
    outer, inner = (CYAN, GREEN) if laser else (YELLOW, ORANGE)
    for _ in range(4):
        d = ImageDraw.Draw(canvas)
        star(d, -0.5, -0.5, 30, 8, 0, outer, inner, PINK)
        star(d, 255.5, -0.5, 29, 6, 0, outer, PINK)
        canvas = canvas.transpose(Image.Transpose.ROTATE_90)
    rgb = np.array(canvas, dtype=float)
    rng = np.random.default_rng(811)
    if not laser:
        y, x = np.indices((N, N))
        lattice = ((x + y) % 17 < 2) | ((x - y) % 17 < 2)
        rgb[lattice] *= 0.59
        mask = rng.random((N, N)) < 0.23
        rgb[mask] = np.roll(rgb, 9, axis=0)[mask]
    rgb *= rng.normal(0.91, 0.13, (N, N, 1))
    return np.clip(rgb, 0, 255).astype("uint8")


def dds(name, rgba, tile=True):
    size = len(rgba)
    levels = size.bit_length()
    header = [124, 0xA1007, size, size, size * size, 0, levels] + [0] * 11
    header += [32, 4, int.from_bytes(b"DX10", "little")] + [0] * 5
    header += [0x401008, 0, 0, 0, 0, 98 if name.endswith("_ng") else 99, 3, 0, 1, 0]
    with (OUT / (name + ".dds")).open("wb") as f:
        f.write(b"DDS " + pack("<36I", *header))
        for _ in range(levels):
            if tile:
                edge = np.mean([np.rot90(rgba, i)[0] for i in range(4)], axis=0)
                edge = (edge + edge[::-1]) * 0.5
                for i in range(4):
                    np.rot90(rgba, i)[0] = edge
            f.write(compress(rgba, tile))
            if size > 1:
                size //= 2
                rgba = rgba.reshape(size, 2, size, 2, 4).mean((1, 3)).astype("uint8")


def textures():
    pile = np.random.default_rng(179).normal(0, 14, (N, N, 2))
    ng = np.empty((N, N, 4), "uint8")
    ng[:, :, :2] = np.clip(128 + pile, 0, 255)
    ng[:, :, 2] = np.sqrt(127**2 - (pile**2).sum(axis=2)) + 128
    ng[:, :, 3] = 36
    dds("Pile_ng", ng)
    prints = {}
    for name in PRINTS:
        rgb = dye(name)
        cm = np.zeros((N, N, 4), "uint8")
        cm[:, :, :3] = rgb
        dds(name + "_cm", cm)
        add = np.zeros_like(cm)
        add[:, :, 0] = 255
        add[:, :, 1] = cm[:, :, :3].max(axis=2) // (5 if name == "Laser" else 12)
        dds(name + "_add", add)
        prints[name] = Image.fromarray(cm[:, :, :3])
    return prints


def icon(print_image, base, kind, label):
    im = Image.new("RGBA", (128, 128))
    im.paste(print_image.resize((124, 83)), (2, 2))
    pen = ImageDraw.Draw(im)
    pen.rectangle((2, 85, 125, 124), "#122739")
    pen.text(
        (64, 104),
        label,
        font=ImageFont.truetype("DejaVuSans-Bold.ttf", min(31, 175 // len(label))),
        anchor="mm",
        fill="white",
    )
    pen.rectangle((2, 2, 124, 28), "#122739")
    pen.text(
        (64, 15),
        kind,
        font=ImageFont.truetype("DejaVuSans-Bold.ttf", min(17, 177 // len(kind))),
        anchor="mm",
        fill="white",
    )
    dds(base, np.array(im), False)
