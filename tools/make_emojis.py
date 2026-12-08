"""Draws the extra Cyrox v2 emojis in the style of the black & grey glossy pack.

Run:  python tools/make_emojis.py      (needs Pillow; writes into cyrox/assets/emojis/)
The blank tile (tools/tile.png) was rebuilt from the pack's own icons, so new icons match the originals.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Dict, List

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "cyrox" / "assets" / "emojis"
TILE = Image.open(ROOT / "tile.png").convert("RGBA")
S = 4                      # supersampling factor for the glyph masks
LIGHT, DARK = 255, 128     # values used while painting the state mask
DARK_RGB = (26, 26, 30)


class Glyph:
    """Paint with .light(...)/.dark(...) in 128x128 coordinates; order matters (later paints win)."""

    def __init__(self) -> None:
        self.state = Image.new("L", (128 * S, 128 * S), 0)
        self.d = ImageDraw.Draw(self.state)

    @staticmethod
    def _sc(v):
        if isinstance(v, (int, float)):
            return v * S
        return [Glyph._sc(x) for x in v] if isinstance(v, (list, tuple)) else v

    def _paint(self, value: int, kind: str, *args, **kw) -> None:
        if "width" in kw:
            kw["width"] = int(kw["width"] * S)
        if "radius" in kw:
            kw["radius"] = kw["radius"] * S
        args = [self._sc(a) for a in args]
        getattr(self.d, kind)(*args, fill=value, **kw)

    def light(self, kind: str, *args, **kw) -> "Glyph":
        self._paint(LIGHT, kind, *args, **kw)
        return self

    def dark(self, kind: str, *args, **kw) -> "Glyph":
        self._paint(DARK, kind, *args, **kw)
        return self

    def masks(self):
        light = self.state.point(lambda v: 255 if v > 192 else 0)
        dark = self.state.point(lambda v: 255 if 64 < v <= 192 else 0)
        return light, dark


def line(g: Glyph, paint: str, pts, width: float) -> None:
    """Round-capped polyline."""
    fn = g.light if paint == "light" else g.dark
    fn("line", pts, width=width, joint="curve")
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        fn("ellipse", (x - r, y - r, x + r, y + r))


def arrowhead(g: Glyph, paint: str, tip, angle_deg: float, size: float = 14) -> None:
    a = math.radians(angle_deg)
    bx, by = tip[0] - math.cos(a) * size, tip[1] - math.sin(a) * size
    nx, ny = -math.sin(a) * size * 0.85, math.cos(a) * size * 0.85
    (g.light if paint == "light" else g.dark)("polygon", [tip, (bx + nx, by + ny), (bx - nx, by - ny)])


# ------------------------------------------------------------------ glyph designs
def fun() -> Glyph:
    g = Glyph().light("ellipse", (22, 22, 106, 106))
    g.dark("ellipse", (44, 44, 56, 62)).dark("ellipse", (72, 44, 84, 62))
    g.dark("arc", (40, 46, 88, 90), start=25, end=155, width=7)
    return g


def games() -> Glyph:
    g = Glyph().light("rounded_rectangle", (14, 38, 114, 90), radius=26)
    g.light("ellipse", (14, 56, 52, 100)).light("ellipse", (76, 56, 114, 100))
    g.dark("rounded_rectangle", (31, 59, 49, 65), radius=3).dark("rounded_rectangle", (37, 53, 43, 71), radius=3)
    g.dark("ellipse", (80, 54, 90, 64)).dark("ellipse", (92, 64, 102, 74))
    return g


def economy() -> Glyph:
    g = Glyph().light("ellipse", (20, 20, 108, 108))
    g.dark("ellipse", (30, 30, 98, 98), width=4, outline=DARK, fill=None) if False else None
    ring = Image.new("L", g.state.size, 0)
    ImageDraw.Draw(ring).ellipse((30 * S, 30 * S, 98 * S, 98 * S), outline=255, width=4 * S)
    g.state.paste(DARK, mask=ring)
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 54 * S)
    g.d.text((64 * S, 66 * S), "$", font=font, fill=DARK, anchor="mm")
    return g


def tools() -> Glyph:
    g = Glyph().light("rounded_rectangle", (30, 18, 98, 110), radius=10)
    g.dark("rounded_rectangle", (38, 26, 90, 48), radius=4)
    for row in range(3):
        for col in range(3):
            x, y = 38 + col * 19, 56 + row * 16
            g.dark("rounded_rectangle", (x, y, x + 14, y + 11), radius=3)
    return g


def productivity() -> Glyph:
    g = Glyph().light("rounded_rectangle", (24, 20, 104, 108), radius=10)
    for i, y in enumerate((42, 64, 86)):
        line(g, "dark", [(35, y), (40, y + 5), (49, y - 6)], 4.5)
        g.dark("rounded_rectangle", (57, y - 3, 92, y + 3), radius=3)
    return g


def management() -> Glyph:
    g = Glyph()
    for y, kx in ((38, 44), (64, 82), (90, 58)):
        g.light("rounded_rectangle", (20, y - 4, 108, y + 4), radius=4)
        g.dark("ellipse", (kx - 15, y - 15, kx + 15, y + 15))
        g.light("ellipse", (kx - 11, y - 11, kx + 11, y + 11))
        g.dark("ellipse", (kx - 4, y - 4, kx + 4, y + 4))
    return g


def community() -> Glyph:
    g = Glyph()
    for cx, hy, r in ((30, 50, 10), (98, 50, 10)):
        g.light("ellipse", (cx - r, hy - r, cx + r, hy + r))
        g.light("ellipse", (cx - 20, hy + 14, cx + 20, hy + 60))
    g.dark("ellipse", (64 - 17, 24 - 3, 64 + 17, 24 + 31)).dark("ellipse", (24, 62, 104, 150))
    g.light("ellipse", (64 - 14, 24, 64 + 14, 24 + 28)).light("ellipse", (28, 66, 100, 146))
    g.dark("rectangle", (0, 106, 128, 128))
    g.state.paste(0, (0, 106 * S, 128 * S, 128 * S))
    return g


def stop() -> Glyph:
    return Glyph().light("rounded_rectangle", (32, 32, 96, 96), radius=10)


def shuffle() -> Glyph:
    g = Glyph()
    line(g, "light", [(22, 44), (50, 44), (78, 84), (92, 84)], 8)
    line(g, "dark", [(22, 84), (50, 84), (78, 44), (92, 44)], 15)
    line(g, "light", [(22, 84), (50, 84), (78, 44), (92, 44)], 8)
    arrowhead(g, "light", (110, 44), 0, 18)
    arrowhead(g, "light", (110, 84), 0, 18)
    return g


def loop() -> Glyph:
    g = Glyph()
    g.light("arc", (26, 26, 102, 102), start=205, end=335, width=9)
    g.light("arc", (26, 26, 102, 102), start=25, end=155, width=9)
    for center_angle, direction in ((335, 90), (155, 270)):
        a = math.radians(center_angle)
        tip = (64 + 38 * math.cos(a) + math.cos(math.radians(direction)) * 10, 64 + 38 * math.sin(a) + math.sin(math.radians(direction)) * 10)
        arrowhead(g, "light", tip, direction, 20)
    return g


def queue() -> Glyph:
    g = Glyph()
    for y, x2 in ((38, 76), (62, 76), (86, 52)):
        g.light("rounded_rectangle", (22, y - 4, x2, y + 4), radius=4)
    g.light("polygon", [(64, 78), (64, 106), (96, 92)])
    return g


def coin() -> Glyph:
    g = Glyph().light("ellipse", (20, 20, 108, 108))
    ring = Image.new("L", g.state.size, 0)
    ImageDraw.Draw(ring).ellipse((30 * S, 30 * S, 98 * S, 98 * S), outline=255, width=4 * S)
    g.state.paste(DARK, mask=ring)
    pts = []
    for i in range(10):
        r = 26 if i % 2 == 0 else 11
        a = math.radians(-90 + i * 36)
        pts.append((64 + r * math.cos(a), 66 + r * math.sin(a)))
    g.dark("polygon", pts)
    return g


def dice() -> Glyph:
    g = Glyph().light("rounded_rectangle", (22, 22, 106, 106), radius=18)
    for x, y in ((44, 44), (84, 44), (64, 64), (44, 84), (84, 84)):
        g.dark("ellipse", (x - 7, y - 7, x + 7, y + 7))
    return g


def clock() -> Glyph:
    g = Glyph().light("ellipse", (20, 20, 108, 108))
    for x, y in ((64, 31), (97, 64), (64, 97), (31, 64)):
        g.dark("ellipse", (x - 3, y - 3, x + 3, y + 3))
    line(g, "dark", [(64, 64), (64, 42)], 6)
    line(g, "dark", [(64, 64), (82, 74)], 6)
    g.dark("ellipse", (59, 59, 69, 69))
    return g


def calendar() -> Glyph:
    g = Glyph().light("rounded_rectangle", (22, 28, 106, 108), radius=10)
    g.dark("rectangle", (22, 44, 106, 52))
    for r in range(2):
        for c in range(3):
            x, y = 34 + c * 22, 62 + r * 22
            g.dark("rounded_rectangle", (x, y, x + 14, y + 14), radius=3)
    for x in (40, 82):
        g.dark("rounded_rectangle", (x - 5, 16, x + 5, 40), radius=5)
        g.light("rounded_rectangle", (x - 3, 18, x + 3, 38), radius=3)
    return g


def note() -> Glyph:
    g = Glyph().light("polygon", [(28, 18), (78, 18), (100, 40), (100, 110), (28, 110)])
    g.dark("polygon", [(78, 18), (78, 40), (100, 40)])
    for y, x2 in ((58, 88), (74, 88), (90, 70)):
        g.dark("rounded_rectangle", (40, y - 3, x2, y + 3), radius=3)
    return g


def tag() -> Glyph:
    g = Glyph().light("polygon", [(22, 36), (74, 36), (106, 64), (74, 92), (22, 92)])
    g.light("rounded_rectangle", (22, 36, 40, 92), radius=6)
    g.dark("ellipse", (36, 56, 52, 72))
    return g


def user() -> Glyph:
    g = Glyph().light("ellipse", (42, 22, 86, 66)).light("ellipse", (26, 74, 102, 150))
    g.state.paste(0, (0, 108 * S, 128 * S, 128 * S))
    return g


def cake() -> Glyph:
    g = Glyph().light("rounded_rectangle", (22, 76, 106, 108), radius=8).light("rounded_rectangle", (34, 54, 94, 80), radius=8)
    g.dark("rectangle", (22, 79, 106, 83))
    for x in range(34, 100, 14):
        g.dark("ellipse", (x - 4, 54, x + 4, 68))
    g.light("rounded_rectangle", (60, 30, 68, 56), radius=3)
    g.light("polygon", [(64, 12), (72, 24), (64, 32), (56, 24)])
    g.light("ellipse", (56, 14, 72, 34))
    return g


STATIC: Dict[str, Callable[[], Glyph]] = {
    "fun": fun, "games": games, "economy": economy, "tools": tools, "productivity": productivity, "management": management,
    "community": community, "stop": stop, "shuffle": shuffle, "loop": loop, "queue": queue, "coin": coin, "dice": dice,
    "clock": clock, "calendar": calendar, "note": note, "tag": tag, "user": user, "cake": cake,
}
# animation for the new category icons: name -> (kind, file name)
ANIMATED = {"fun": ("bounce", "fun_bounce"), "games": ("wiggle", "games_wiggle"), "economy": ("flip", "economy_flip"),
            "tools": ("wiggle", "tools_wiggle"), "productivity": ("pulse", "productivity_pulse"),
            "management": ("float", "management_float"), "community": ("bounce", "community_bounce")}

# ------------------------------------------------------------------ rendering
_GRADIENT = Image.new("RGBA", (128, 128))
for _y in range(128):
    c = max(150, min(232, int(219 + (40 - _y) * 0.5)))
    ImageDraw.Draw(_GRADIENT).line([(0, _y), (127, _y)], fill=(c, c, c + 4, 255))


def render(g: Glyph, transform: Callable[[Image.Image], Image.Image] = lambda m: m) -> Image.Image:
    light4, dark4 = g.masks()
    light4, dark4 = transform(light4), transform(dark4)
    light = light4.resize((128, 128), Image.LANCZOS)
    dark = dark4.resize((128, 128), Image.LANCZOS)
    out = TILE.copy()
    shadow = ImageChops.offset(light, 0, 3).filter(ImageFilter.GaussianBlur(2)).point(lambda v: int(v * 0.5))
    out.alpha_composite(Image.merge("RGBA", (Image.new("L", (128, 128), 0),) * 3 + (shadow,)))
    glyph = _GRADIENT.copy()
    glyph.putalpha(light)
    out.alpha_composite(glyph)
    detail = Image.new("RGBA", (128, 128), DARK_RGB + (255,))
    detail.putalpha(ImageChops.multiply(dark, light.point(lambda v: 255 if v > 8 else 0)) if False else dark)
    out.alpha_composite(detail)
    out.putalpha(TILE.getchannel("A"))
    return out


def affine(mask: Image.Image, scale_x=1.0, scale_y=1.0, rot=0.0, dx=0.0, dy=0.0) -> Image.Image:
    cx = cy = 64 * S
    a = math.radians(rot)
    cos, sin = math.cos(a), math.sin(a)
    # inverse mapping for Image.transform
    ia = cos / scale_x
    ib = sin / scale_x
    ic = -sin / scale_y
    id_ = cos / scale_y
    ox = cx - dx * S - (ia * cx + ib * cy)
    oy = cy - dy * S - (ic * cx + id_ * cy)
    return mask.transform(mask.size, Image.AFFINE, (ia, ib, ox, ic, id_, oy), resample=Image.BICUBIC)


def frames_for(kind: str, g: Glyph, n: int = 16) -> List[Image.Image]:
    frames = []
    for i in range(n):
        t = i / n * 2 * math.pi
        if kind == "bounce":
            tf = lambda m, t=t: affine(m, dy=-7 * abs(math.sin(t / 2)), scale_y=1 + 0.04 * math.cos(t))
        elif kind == "wiggle":
            tf = lambda m, t=t: affine(m, rot=9 * math.sin(t))
        elif kind == "flip":
            tf = lambda m, t=t: affine(m, scale_x=max(0.12, abs(math.cos(t / 2))))
        elif kind == "pulse":
            tf = lambda m, t=t: affine(m, scale_x=1 + 0.09 * math.sin(t), scale_y=1 + 0.09 * math.sin(t))
        else:  # float
            tf = lambda m, t=t: affine(m, dy=3.5 * math.sin(t))
        frames.append(render(g, tf))
    return frames


def save_gif(frames: List[Image.Image], path: Path, ms: int = 60) -> None:
    pal = []
    for f in frames:
        rgb = f.convert("RGB").quantize(colors=255, method=Image.MEDIANCUT, dither=Image.NONE)
        transparent = f.getchannel("A").point(lambda a: 255 if a < 128 else 0)
        rgb.paste(255, transparent)
        pal.append(rgb)
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=ms, loop=0, disposal=2, transparency=255, optimize=False)


def main() -> None:
    (OUT / "png").mkdir(parents=True, exist_ok=True)
    (OUT / "gif").mkdir(parents=True, exist_ok=True)
    for name, fn in STATIC.items():
        render(fn()).save(OUT / "png" / f"{name}.png", optimize=True)
    for name, (kind, fname) in ANIMATED.items():
        save_gif(frames_for(kind, STATIC[name]()), OUT / "gif" / f"{fname}.gif")
    print(f"wrote {len(STATIC)} static and {len(ANIMATED)} animated emojis to {OUT}")


if __name__ == "__main__":
    main()
