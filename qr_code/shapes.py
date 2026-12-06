from __future__ import annotations

from functools import lru_cache
from math import cos, sin, tau

from PIL import Image, ImageDraw
from qrcode.image.styles.moduledrawers.pil import SquareModuleDrawer


# Coordinates follow a 100 × 100 module. Both exporters and the editor use them.
DECORATIVE_SHAPES = {
    "diamond": ("Losange", ((50, 0), (74, 15), (100, 50), (74, 85),
                           (50, 100), (26, 85), (0, 50), (26, 15))),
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
CONNECTED_SHAPES = {
    "angular": (35, 35, 35, 35),
    "swirl": (-48, 48, -48, 48),
}
FINDER_SHAPES = {
    "sculpted": ((-18, 30, -18, 30), (-13, 26, -13, 26), (-31, -31, -31, -31)),
    "angular": ((19, 19, 19, 19), (15, 15, 15, 15), (33, 33, 33, 33)),
    "round_window": ((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)),
    "scalloped": ((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)),
    "beaded": ((0, 0, 0, 0), (0, 0, 0, 0), (12, 12, 12, 12)),
    "slanted": ((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)),
    "concave": ((-16, -16, -16, -16), (-13, -13, -13, -13), (-12, -12, -12, -12)),
    **{
        style: tuple(tuple(radius if enabled else 0 for enabled in corners) for radius in (36, 31, 32))
        for style, corners in {
            "soft_ne": (True, False, False, False),
            "soft_se": (False, True, False, False),
            "soft_sw": (False, False, True, False),
            "soft_nw": (False, False, False, True),
            "soft_slash": (True, False, True, False),
            "soft_backslash": (False, True, False, True),
            "soft_top": (True, False, False, True),
            "soft_right": (True, True, False, False),
            "soft_bottom": (False, True, True, False),
            "soft_left": (False, False, True, True),
        }.items()
    },
}


@lru_cache(maxsize=64)
def contour(corners, angular=False):
    """Trace exposed corners clockwise, starting with the top right."""
    points = []
    for turns, radius in enumerate(corners):
        size = abs(radius)
        start, end = (100 - size, 0), (100, size)
        control = (100 - size, size) if radius < 0 else (100, 0)
        steps = 1 if angular or not radius else 6
        for i in range(steps + 1):
            t = i / steps
            u = 1 - t
            x = u * u * start[0] + 2 * t * u * control[0] + t * t * end[0]
            y = u * u * start[1] + 2 * t * u * control[1] + t * t * end[1]
            for _ in range(turns):
                x, y = 100 - y, x
            points.append((x, y))
    return tuple(points)


def connected_contour(style, north, east, south, west):
    if style == "swirl" and not any((north, east, south, west)):
        return CIRCLE
    joined = (north or east, east or south, south or west, west or north)
    corners = tuple(0 if neighbor else radius for neighbor, radius in zip(joined, CONNECTED_SHAPES[style]))
    return contour(corners, angular=style == "angular")


CIRCLE = tuple((50 + 50 * cos(i * tau / 40), 50 + 50 * sin(i * tau / 40)) for i in range(40))
STAMP = tuple(
    point
    for edge in (
        [(i * 5, 1.8 * (i % 2)) for i in range(20)],
        [(100 - 1.8 * (i % 2), i * 5) for i in range(20)],
        [(100 - i * 5, 100 - 1.8 * (i % 2)) for i in range(20)],
        [(1.8 * (i % 2), 100 - i * 5) for i in range(20)],
    )
    for point in edge
)
SLANT = ((0, 0), (100, 4), (100, 100), (0, 96))
_BEAD_EDGE = tuple((i * 2.5, 1.9 * (1 - cos(i * tau * 6 / 40))) for i in range(40))
BEADS = (
    *_BEAD_EDGE,
    *((100 - y, x) for x, y in _BEAD_EDGE),
    *((100 - x, 100 - y) for x, y in _BEAD_EDGE),
    *((y, 100 - x) for x, y in _BEAD_EDGE),
)

def vertical_bars():
    gap = 9
    width = (100 - 2 * gap) / 3
    radius = width / 2
    return tuple(
        tuple(
            (left + radius * (1 + cos(angle)), center + radius * sin(angle))
            for center, start in ((radius, -0.5), (100 - radius, 0))
            for angle in ((start + i / 16) * tau for i in range(9))
        )
        for left in (0, width + gap, 2 * (width + gap))
    )


VERTICAL_BARS = vertical_bars()
CENTER_SUPPORT_OPACITY = 0.68
_BAR_SUPPORT = ((2, 14), (98, 14), (98, 86), (2, 86))
CENTER_SUPPORTS = {
    "bars": _BAR_SUPPORT,
    "bars_horizontal": tuple((100 - y, x) for x, y in _BAR_SUPPORT),
    "dot_grid": contour((14,) * 4),
}
CENTER_SHAPES = {
    "square": (contour((0,) * 4),),
    "circle": (CIRCLE,),
    "soft_square": (contour((28,) * 4),),
    "rounded_corner": (contour((5, 42, 5, 5)),),
    "leaf": (contour((43, 6, 43, 6)),),
    "slanted": (SLANT,),
    "beaded": (BEADS,),
    "concave": (contour((-19,) * 4),),
    "diamond": (((50, 0), (79, 10), (100, 50), (79, 90),
                 (50, 100), (21, 90), (0, 50), (21, 10)),),
    "star": (((50, 0), (71, 19), (100, 31), (89, 58), (92, 95),
              (50, 86), (8, 95), (11, 58), (0, 31), (29, 19)),),
    "flower": (((50, 12), (63, 4), (77, 3), (90, 10), (97, 23), (96, 37),
                (88, 50), (96, 63), (97, 77), (90, 90), (77, 97), (63, 96),
                (50, 88), (37, 96), (23, 97), (10, 90), (3, 77), (4, 63),
                (12, 50), (4, 37), (3, 23), (10, 10), (23, 3), (37, 4)),),
    "dot_grid": tuple(
        tuple((x + px * 0.30, y + py * 0.30) for px, py in CIRCLE)
        for y in (0, 35, 70) for x in (0, 35, 70)
    ),
    "pinwheel": (contour((-22,) * 4),),
    "saltire": (((0, 0), (32, 0), (50, 23), (68, 0), (100, 0), (100, 32),
                 (77, 50), (100, 68), (100, 100), (68, 100), (50, 77), (32, 100),
                 (0, 100), (0, 68), (23, 50), (0, 32)),),
    "bars": VERTICAL_BARS,
    "bars_horizontal": tuple(tuple((100 - y, x) for x, y in bar) for bar in VERTICAL_BARS),
    **{style: (DECORATIVE_SHAPES[style][1],) for style in DECORATIVE_EYES},
    "cross": (((18, 0), (82, 0), (82, 18), (100, 18), (100, 82), (82, 82),
               (82, 100), (18, 100), (18, 82), (0, 82), (0, 18), (18, 18)),),
}


def finder_layers(style, center=None):
    corners = FINDER_SHAPES.get(style, ((0,) * 4,) * 3)
    outer, inner, default = (contour(radii, angular=style == "angular") for radii in corners)
    centers = (default,)
    if style == "scalloped":
        outer = inner = STAMP
    elif style == "beaded":
        outer = inner = BEADS
    elif style == "slanted":
        outer = inner = SLANT
    elif style == "round_window":
        center = center or "bars"
        # A larger window works with the bars. Other centers leave less ink.
        inner = contour(((46 if center in CENTER_SUPPORTS else 10),) * 4)
    elif style == "circle":
        outer = inner = CIRCLE
        centers = (CIRCLE,)
    elif style == "rounded":
        outer, inner, default = (contour((radius,) * 4) for radius in (12, 12, 15))
        centers = (default,)
    elif style in DECORATIVE_EYES:
        centers = (DECORATIVE_SHAPES[style][1],)
    yield 0, 7, outer, 1
    yield 1, 5, inner, 0
    # A lighter backing preserves the finder response across gaps in the center.
    if center in CENTER_SUPPORTS:
        yield 2, 3, CENTER_SUPPORTS[center], CENTER_SUPPORT_OPACITY
    for points in CENTER_SHAPES[center] if center else centers:
        yield 2, 3, points, 1


def positioned(points, x=0, y=0, size=100):
    return [(x + px * size / 100, y + py * size / 100) for px, py in points]


def contour_path(points, x=0, y=0, size=100):
    return "M" + "L".join(f"{px:.3f},{py:.3f}" for px, py in positioned(points, x, y, size)) + "Z"


def finder_outline_sample_path(style):
    return "".join(contour_path(points, inset * 100, inset * 100, span * 100)
                   for inset, span, points, _ in finder_layers(style) if inset < 2)


def polygon_points(style: str, x=0, y=0, size=100):
    return positioned(DECORATIVE_SHAPES[style][1], x, y, size)


def shape_mask(style: str, size: int) -> Image.Image:
    return contour_mask(DECORATIVE_SHAPES[style][1], size)


def contour_mask(points, size):
    scale = 4
    mask = Image.new("L", (size * scale, size * scale), 255)
    ImageDraw.Draw(mask).polygon(positioned(points, size=size * scale - 1), fill=0)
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


class ConnectedModuleDrawer(PolygonModuleDrawer):
    needs_neighbors = True

    def initialize(self, img):
        self.img = img
        self.tiles = {}

    def drawrect(self, box, active):
        if not active:
            return
        neighbors = (active.N, active.E, active.S, active.W)
        if neighbors not in self.tiles:
            points = connected_contour(self.style, *neighbors)
            self.tiles[neighbors] = contour_mask(points, self.img.box_size)
        self.img._img.paste(self.tiles[neighbors], box[0])
