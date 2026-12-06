from __future__ import annotations

from PIL import Image, ImageDraw
from qrcode.image.styles.moduledrawers.pil import SquareModuleDrawer


# Coordinates follow a 100 × 100 module. Both exporters and the editor use them.
DECORATIVE_SHAPES = {
    "diamond": ("Losange", ((50, 0), (100, 50), (50, 100), (0, 50))),
    "hexagon": ("Hexagone", ((24, 0), (76, 0), (100, 50), (76, 100), (24, 100), (0, 50))),
    "octagon": ("Octogone", ((24, 0), (76, 0), (100, 24), (100, 76), (76, 100), (24, 100), (0, 76), (0, 24))),
    "beveled": ("Coins coupés", ((24, 0), (100, 0), (100, 76), (76, 100), (0, 100), (0, 24))),
    "heart": ("Cœur", ((50, 20), (37, 7), (22, 3), (10, 9), (2, 22), (1, 38), (8, 54),
                       (26, 75), (50, 98), (74, 75), (92, 54), (99, 38), (98, 22), (90, 9), (78, 3), (63, 7))),
    "star": ("Étoile", ((50, 0), (67, 29), (100, 37), (78, 60), (81, 98),
                       (50, 83), (19, 98), (22, 60), (0, 37), (33, 29))),
    "drop": ("Goutte", ((50, 0), (73, 24), (91, 48), (99, 65), (97, 81), (83, 94), (65, 99),
                       (35, 99), (17, 94), (3, 81), (1, 65), (9, 48), (27, 24))),
    "petal": ("Pétales", ((50, 0), (65, 6), (72, 26), (93, 34), (100, 50), (93, 66), (72, 74),
                         (65, 94), (50, 100), (35, 94), (28, 74), (7, 66), (0, 50), (7, 34), (28, 26), (35, 6))),
    "cross": ("Croix", ((25, 0), (75, 0), (75, 25), (100, 25), (100, 75), (75, 75),
                       (75, 100), (25, 100), (25, 75), (0, 75), (0, 25), (25, 25))),
}

# Some silhouettes are readable as data modules but disrupt finder detection.
DECORATIVE_EYES = ("hexagon", "octagon", "beveled", "heart", "drop", "cross")


def polygon_points(style: str, x=0, y=0, size=100):
    return [(x + px * size / 100, y + py * size / 100) for px, py in DECORATIVE_SHAPES[style][1]]


def shape_mask(style: str, size: int) -> Image.Image:
    scale = 4
    mask = Image.new("L", (size * scale, size * scale), 255)
    ImageDraw.Draw(mask).polygon(polygon_points(style, size=size * scale - 1), fill=0)
    return mask.resize((size, size), Image.Resampling.LANCZOS)


class PolygonModuleDrawer(SquareModuleDrawer):
    def __init__(self, style: str) -> None:
        self.style = style

    def initialize(self, img) -> None:
        super().initialize(img)
        self.tile = shape_mask(self.style, img.box_size)

    def drawrect(self, box, is_active: bool) -> None:
        if is_active:
            self.img._img.paste(self.tile, box[0])
