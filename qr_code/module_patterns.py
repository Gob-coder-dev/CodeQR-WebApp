from __future__ import annotations

from functools import lru_cache
from math import cos, radians, sin, tau

from qr_code.shapes import CENTER_SHAPES, DECORATIVE_SHAPES, contour, contour_path


MODULE_PATTERNS = {
    "sparkle": "Éclats",
    "soft_plus": "Croix douces",
    "diagonal_cross": "Croix diagonales",
    "tilted_squares": "Carrés inclinés",
    "blob": "Bulles liées",
    "rounded_clusters": "Amas arrondis",
    "faceted": "Facettes",
    "ribbon": "Rubans",
    "ellipse": "Ellipses liées",
}

# Starting at the top-right corner, then traveling clockwise.
CORNERS = ((0, 1, 4), (1, 2, 5), (2, 3, 6), (3, 0, 7))
NEIGHBORS = ((-1, 0), (0, 1), (1, 0), (0, -1), (-1, 1), (1, 1), (1, -1), (-1, -1))
LINKED_CORNERS = {
    "rounded_clusters": (42, 42, 42, 42),
    "faceted": (43, 43, 43, 43),
    "ribbon": (62, 24, 62, 24),
    "ellipse": (-48, 48, -48, 48),
}


def around(points, turns):
    for _ in range(turns):
        points = tuple((100 - y, x) for x, y in points)
    return points


def curve(start, control, end):
    return tuple(
        tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t ** 2 * c for a, b, c in zip(start, control, end))
        for t in (0, 1 / 6, 2 / 6, 3 / 6, 4 / 6, 5 / 6, 1)
    )


def ellipse(rx, ry, angle=0):
    theta = radians(angle)
    return tuple(
        (50 + rx * cos(t) * cos(theta) - ry * sin(t) * sin(theta),
         50 + rx * cos(t) * sin(theta) + ry * sin(t) * cos(theta))
        for t in (i * tau / 32 for i in range(32))
    )


def rotated_square(angle):
    theta = radians(angle)
    return tuple((50 + x * cos(theta) - y * sin(theta), 50 + x * sin(theta) + y * cos(theta))
                 for x, y in ((-40, -40), (40, -40), (40, 40), (-40, 40)))


def soft_plus_points():
    # Round off the end of each arm and keep the junctions square.
    arm = (*curve((30, 16), (30, 4), (42, 4)),
           *curve((58, 4), (70, 4), (70, 16)), (70, 30))
    return tuple(point for turn in range(4) for point in around(arm, turn))


UNIT_PATTERNS = {
    "sparkle": tuple(point for turn in range(4)
                     for point in around(curve((50, 0), (69, 29), (100, 50)), turn)),
    "soft_plus": soft_plus_points(),
    "diagonal_cross": CENTER_SHAPES["saltire"][0],
}


@lru_cache(maxsize=4096)
def cell_paths(style, active, neighbors, phase):
    if not active:
        if style not in {"blob", "ribbon", "ellipse", "faceted"}:
            return ()
        # A concave join can only enter a white cell from a solid three-cell corner.
        relief = 29 if style in {"blob", "ellipse"} else 23
        edge = ((100 - relief, 0), (100, relief)) if style in {"ribbon", "faceted"} else curve(
            (100 - relief, 0), (100 - relief, relief), (100, relief),
        )
        return tuple(around(((100, 0), *edge), turn)
                     for turn, (a, b, diagonal) in enumerate(CORNERS)
                     if neighbors[a] and neighbors[b] and neighbors[diagonal])

    if style in UNIT_PATTERNS:
        return (UNIT_PATTERNS[style],)
    if style == "tilted_squares":
        return (rotated_square((-12, 9, 0, 13)[phase]),)
    if style == "blob":
        arm = ((30, 50), (36, 0), (64, 0), (70, 50))
        return (ellipse(42, 42), *(around(arm, turn) for turn in range(4) if neighbors[turn]))

    if not any(neighbors[:4]):
        diagonal = next((turn for turn, linked in enumerate(neighbors[4:]) if linked), None)
        if style == "faceted":
            return (DECORATIVE_SHAPES["diamond"][1],)
        if style == "ellipse":
            angle = (phase % 2) * 90 - 45 if diagonal is None else diagonal * 90 - 45
            return (ellipse(51, 30, angle),)
        if style == "rounded_clusters":
            return (ellipse(46, 46),)

    radii = LINKED_CORNERS[style]
    corners = tuple(
        0 if neighbors[a] or neighbors[b] else radius // 3 if neighbors[d] else radius
        for (a, b, d), radius in zip(CORNERS, radii)
    )
    return (contour(corners, angular=style in {"faceted", "ribbon"}),)


def pattern_tiles(style, grid, reserved):
    count = len(grid)
    for row in range(count):
        for col in range(count):
            if reserved[row][col]:
                continue
            neighbors = tuple(
                bool(grid[y][x]) and not reserved[y][x] if 0 <= y < count and 0 <= x < count else False
                for y, x in ((row + dy, col + dx) for dy, dx in NEIGHBORS)
            )
            parts = cell_paths(style, bool(grid[row][col]), neighbors, (row * 3 + col * 5 + row * col) % 4)
            if parts:
                yield row, col, parts


def pattern_sample_path(style, rows):
    grid = tuple(tuple(cell == "1" for cell in row) for row in rows)
    cell_size = 300 / len(grid)
    reserved = ((False,) * len(grid),) * len(grid)
    return "".join(contour_path(points, col * cell_size, row * cell_size, cell_size)
                   for row, col, parts in pattern_tiles(style, grid, reserved) for points in parts)
