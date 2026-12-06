from __future__ import annotations

import io
from base64 import b64encode
from functools import lru_cache, partial
from typing import BinaryIO

import qrcode
from PIL import Image, ImageChops, ImageDraw, ImageOps
from qrcode.image.styles.colormasks import (
    HorizontalGradiantColorMask,
    RadialGradiantColorMask,
    SolidFillColorMask,
    SquareGradiantColorMask,
    VerticalGradiantColorMask,
)
from qrcode.image.styles.moduledrawers.pil import (
    CircleModuleDrawer,
    GappedSquareModuleDrawer,
    HorizontalBarsDrawer,
    RoundedModuleDrawer,
    SquareModuleDrawer,
    VerticalBarsDrawer,
)

from qr_code.module_patterns import MODULE_PATTERNS, pattern_tiles
from qr_code.options import (
    DEFAULT_LOGO_SIZE_RATIO,
    DEFAULT_MODULE_STYLE,
    MAX_LOGO_BYTES,
    MAX_LOGO_DIMENSION,
    MAX_LOGO_PIXELS,
    QRCodeRequestError,
    color_to_hex,
    resolve_color_mode,
    resolve_eye_style,
    resolve_module_style,
)
from qr_code.shapes import (
    CONNECTED_SHAPES, DECORATIVE_EYES, DECORATIVE_SHAPES, FINDER_SHAPES,
    ConnectedModuleDrawer, PolygonModuleDrawer, connected_contour, contour_path,
    finder_layers, polygon_points, positioned, shape_mask,
)


MODULE_DRAWERS = {
    "square": SquareModuleDrawer,
    "rounded": lambda: RoundedModuleDrawer(radius_ratio=0.85),
    "circle": CircleModuleDrawer,
    "gapped": lambda: GappedSquareModuleDrawer(size_ratio=0.82),
    "vertical": lambda: VerticalBarsDrawer(horizontal_shrink=0.82),
    "horizontal": lambda: HorizontalBarsDrawer(vertical_shrink=0.82),
    **{style: partial(PolygonModuleDrawer, style) for style in DECORATIVE_SHAPES},
    **{style: partial(ConnectedModuleDrawer, style) for style in CONNECTED_SHAPES},
    **{style: SquareModuleDrawer for style in MODULE_PATTERNS},
}

EYE_DRAWERS = {
    "square": SquareModuleDrawer,
    "rounded": lambda: RoundedModuleDrawer(radius_ratio=0.85),
    "circle": CircleModuleDrawer,
    **{style: SquareModuleDrawer for style in DECORATIVE_EYES},
    **{style: SquareModuleDrawer for style in FINDER_SHAPES},
}

SVG_GAPPED_RATIO = 0.82
SVG_BAR_RATIO = 0.82
SVG_ROUNDED_RADIUS_RATIO = 0.42
LOGO_FORMATS = ("PNG", "JPEG", "WEBP")
LOGO_DIMENSIONS_ERROR = "Logo dimensions must fit within 4096 pixels per side and 8 megapixels."


def build_color_mask(
    color_mode: str,
    foreground: tuple[int, int, int],
    foreground_2: tuple[int, int, int],
    background: tuple[int, int, int],
    transparent_background: bool,
):
    mode = resolve_color_mode(color_mode)
    back_color = (*background, 0) if transparent_background else background
    front_color = (*foreground, 255) if transparent_background else foreground
    front_color_2 = (*foreground_2, 255) if transparent_background else foreground_2

    if mode == "solid":
        return SolidFillColorMask(back_color=back_color, front_color=front_color)

    if mode == "horizontal":
        return HorizontalGradiantColorMask(
            back_color=back_color,
            left_color=front_color,
            right_color=front_color_2,
        )

    if mode == "vertical":
        return VerticalGradiantColorMask(
            back_color=back_color,
            top_color=front_color,
            bottom_color=front_color_2,
        )

    if mode == "radial":
        return RadialGradiantColorMask(
            back_color=back_color,
            center_color=front_color,
            edge_color=front_color_2,
        )

    return SquareGradiantColorMask(
        back_color=back_color,
        center_color=front_color,
        edge_color=front_color_2,
    )


def build_module_drawer(module_style: str):
    style = resolve_module_style(module_style, MODULE_DRAWERS)
    drawer_factory = MODULE_DRAWERS.get(style)
    return drawer_factory()


def build_eye_drawer(eye_style: str, module_style: str):
    style = effective_eye_style(eye_style, module_style)
    return EYE_DRAWERS[style]()


def effective_eye_style(eye_style: str, module_style: str) -> str:
    style = resolve_eye_style(eye_style, EYE_DRAWERS)
    if style == "match":
        return module_style if module_style in {"square", "rounded"} else "square"
    return style


@lru_cache(maxsize=40)
def function_modules(version: int) -> tuple[tuple[bool, ...], ...]:
    # Build only the QR function patterns, leaving data cells unset.
    blank = qrcode.QRCode(version=version)
    count = blank.modules_count = version * 4 + 17
    blank.modules = [[None] * count for _ in range(count)]
    for row, col in ((0, 0), (0, count - 7), (count - 7, 0)):
        blank.setup_position_probe_pattern(row, col)
    blank.setup_position_adjust_pattern()
    blank.setup_timing_pattern()
    blank.setup_type_info(test=True, mask_pattern=0)
    if version >= 7:
        blank.setup_type_number(test=True)
    return tuple(tuple(cell is not None for cell in row) for row in blank.modules)


def colorize_qr(
    image: Image.Image,
    mode: str,
    foreground: tuple[int, int, int],
    foreground_2: tuple[int, int, int],
    background: tuple[int, int, int],
    transparent: bool,
) -> Image.Image:
    if mode == "solid" and not transparent and foreground == (0, 0, 0) and background == (255, 255, 255):
        return image

    whites = image.convert("L")
    if mode == "solid":
        result = Image.new("RGB", image.size, foreground)
    else:
        ramp = gradient_ramp(mode, image.width)
        result = ImageOps.colorize(ramp, foreground, foreground_2)

    if transparent:
        result.putalpha(ImageOps.invert(whites))
    else:
        result.paste(background, mask=whites)
    return result


def gradient_ramp(mode: str, size: int) -> Image.Image:
    if mode == "radial":
        return Image.radial_gradient("L").resize((size, size), Image.Resampling.BILINEAR)

    if mode == "square":
        distance = Image.new("L", (size, 1))
        distance.putdata([round(255 * abs(2 * (x + 0.5) / size - 1)) for x in range(size)])
        horizontal = distance.resize((size, size), Image.Resampling.NEAREST)
        return ImageChops.lighter(horizontal, horizontal.transpose(Image.Transpose.TRANSPOSE))

    linear = Image.linear_gradient("L")
    if mode == "horizontal":
        linear = linear.transpose(Image.Transpose.TRANSPOSE)
    return linear.resize((size, size), Image.Resampling.BILINEAR)


def load_logo_image(logo_file: BinaryIO | None) -> Image.Image | None:
    if logo_file is None:
        return None

    logo_bytes = logo_file.read(MAX_LOGO_BYTES + 1)
    if not logo_bytes:
        return None

    if len(logo_bytes) > MAX_LOGO_BYTES:
        raise QRCodeRequestError("Logo image must be 2 MB or smaller.")

    try:
        with Image.open(io.BytesIO(logo_bytes), formats=LOGO_FORMATS) as logo:
            if max(logo.size) > MAX_LOGO_DIMENSION or logo.width * logo.height > MAX_LOGO_PIXELS:
                raise QRCodeRequestError(LOGO_DIMENSIONS_ERROR)
            pixels = logo.convert("RGBA")
            pixels.info.clear()
            return pixels
    except Image.DecompressionBombError as error:
        raise QRCodeRequestError(LOGO_DIMENSIONS_ERROR) from error
    except OSError as error:
        raise QRCodeRequestError("Logo must be a valid PNG, JPEG, or WebP image.") from error


def paste_logo(
    image: Image.Image,
    logo: Image.Image,
    logo_box: tuple[int, int, int, int],
) -> Image.Image:
    canvas = image.convert("RGBA")
    logo_left, logo_top, _, _ = logo_box
    canvas.alpha_composite(logo, (logo_left, logo_top))
    return canvas


def prepare_logo(
    logo: Image.Image,
    image_size: int,
    logo_size_ratio: float = DEFAULT_LOGO_SIZE_RATIO,
) -> tuple[Image.Image, tuple[int, int, int, int]] | None:
    logo_size = int(image_size * logo_size_ratio)
    logo = crop_transparent_padding(logo)
    if logo is None:
        return None

    logo.thumbnail((logo_size, logo_size), Image.Resampling.LANCZOS)
    if logo.width == 0 or logo.height == 0:
        return None

    logo_left = (image_size - logo.width) // 2
    logo_top = (image_size - logo.height) // 2
    logo_box = (logo_left, logo_top, logo_left + logo.width, logo_top + logo.height)
    return logo, logo_box


def place_logo(logo: Image.Image, matrix: qrcode.QRCode, image_size: int, ratio: float):
    step = matrix.box_size
    border = matrix.border
    protected = function_modules(matrix.version)
    near = (border + 7) * step
    far = image_size - near
    prepared = prepare_logo(logo, image_size, min(ratio, (far - near) / image_size))
    if prepared is None:
        return None

    def fits(box):
        left, top, right, bottom = box
        if min(left, top) < near or max(right, bottom) > far:
            return False
        first_col, last_col = left // step - border, (right - 1) // step - border
        first_row, last_row = top // step - border, (bottom - 1) // step - border
        return not any(any(row[first_col:last_col + 1]) for row in protected[first_row:last_row + 1])

    image, box = prepared
    if fits(box):
        return prepared

    # Keep the logo close to the center when an alignment pattern occupies it.
    reach = matrix.modules_count // 5
    offsets = range(-reach, reach + 1)
    positions = sorted(((x * x + y * y, x * step, y * step) for x in offsets for y in offsets))
    original = image
    for size in range(max(original.size), 0, -step):
        image = original.copy()
        image.thumbnail((size, size), Image.Resampling.LANCZOS)
        left, top = (image_size - image.width) // 2, (image_size - image.height) // 2
        for _, dx, dy in positions:
            box = (left + dx, top + dy, left + dx + image.width, top + dy + image.height)
            if fits(box):
                return image, box
    raise QRCodeRequestError("The logo cannot fit without covering QR markers.")


def crop_transparent_padding(logo: Image.Image) -> Image.Image | None:
    alpha_bbox = logo.getchannel("A").getbbox()
    if alpha_bbox is None:
        return None

    return logo.crop(alpha_bbox)


def clear_intersecting_modules(
    qr_code: qrcode.QRCode,
    clear_box: tuple[int, int, int, int],
) -> None:
    box_size = qr_code.box_size
    border = qr_code.border

    for row, module_row in enumerate(qr_code.modules):
        for col, is_active in enumerate(module_row):
            if not is_active:
                continue

            left = (col + border) * box_size
            top = (row + border) * box_size
            right = left + box_size
            bottom = top + box_size

            if not boxes_intersect((left, top, right, bottom), clear_box):
                continue

            qr_code.modules[row][col] = False


def boxes_intersect(
    first: tuple[int, int, int, int],
    second: tuple[int, int, int, int],
) -> bool:
    first_left, first_top, first_right, first_bottom = first
    second_left, second_top, second_right, second_bottom = second
    return (
        first_left < second_right
        and first_right > second_left
        and first_top < second_bottom
        and first_bottom > second_top
    )


def trim_number(value: float | int) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def is_eye_module(row: int, col: int, module_count: int) -> bool:
    return (
        (row < 7 and col < 7)
        or (row < 7 and module_count - col < 8)
        or (module_count - row < 8 and col < 7)
    )


def finder_origins(matrix: qrcode.QRCode) -> tuple[tuple[int, int], ...]:
    near = matrix.border * matrix.box_size
    far = (matrix.border + matrix.modules_count - 7) * matrix.box_size
    return (near, near), (far, near), (near, far)


def draw_circular_eyes(image: Image.Image, matrix: qrcode.QRCode) -> None:
    scale = 4
    module = matrix.box_size * scale
    size = 7 * module
    finder = Image.new("L", (size, size), 255)
    draw = ImageDraw.Draw(finder)
    for inset, fill in ((0, 0), (module, 255), (2 * module, 0)):
        edge = size - 1 - inset
        draw.ellipse((inset, inset, edge, edge), fill=fill)
    finder = finder.resize((size // scale, size // scale), Image.Resampling.LANCZOS)
    for origin in finder_origins(matrix):
        image.paste(finder, origin)


def svg_circular_eyes(matrix: qrcode.QRCode, fill: str) -> str:
    module = matrix.box_size
    shapes = []
    for left, top in finder_origins(matrix):
        x = trim_number(left + 3.5 * module)
        y = trim_number(top + 3.5 * module)
        ring = f'<circle cx="{x}" cy="{y}" r="{3 * module}"'
        shapes.append(f'{ring} fill="none" stroke="{fill}" stroke-width="{module}"/>')
        shapes.append(f'<circle cx="{x}" cy="{y}" r="{trim_number(1.5 * module)}" fill="{fill}"/>')
    return "".join(shapes)


def is_eye_core(row: int, col: int, count: int) -> bool:
    near_row, near_col = 2 <= row < 5, 2 <= col < 5
    return (
        (near_row and (near_col or count - 5 <= col < count - 2))
        or (near_col and count - 5 <= row < count - 2)
    )


def draw_eye_cores(image: Image.Image, matrix: qrcode.QRCode, style: str) -> None:
    module = matrix.box_size
    core = shape_mask(style, 3 * module)
    for left, top in finder_origins(matrix):
        image.paste(core, (left + 2 * module, top + 2 * module))


def svg_eye_cores(matrix: qrcode.QRCode, style: str, fill: str) -> str:
    module = matrix.box_size
    return "".join(svg_shape(style, left + 2 * module, top + 2 * module, 3 * module, fill)
                   for left, top in finder_origins(matrix))


def draw_custom_finders(image: Image.Image, matrix: qrcode.QRCode, style: str, center=None) -> None:
    scale = 4
    step = matrix.box_size * scale
    mask = Image.new("L", (7 * step, 7 * step), 255)
    draw = ImageDraw.Draw(mask)
    for inset, span, points, opacity in finder_layers(style, center):
        draw.polygon(
            positioned(points, inset * step, inset * step, span * step - 1),
            fill=round(255 * (1 - opacity)),
        )
    tile = mask.resize((7 * matrix.box_size,) * 2, Image.Resampling.LANCZOS)
    for index, origin in enumerate(finder_origins(matrix)):
        if style == "sculpted" and index:
            axis = Image.Transpose.FLIP_LEFT_RIGHT if index == 1 else Image.Transpose.FLIP_TOP_BOTTOM
            image.paste(tile.transpose(axis), origin)
        else:
            image.paste(tile, origin)


def svg_custom_finders(matrix: qrcode.QRCode, style: str, fill: str, center=None) -> str:
    shapes = []
    module = matrix.box_size
    size = module * 7
    layers = tuple(finder_layers(style, center))
    for index, (x, y) in enumerate(finder_origins(matrix)):
        transform = ""
        if style == "sculpted" and index == 1:
            transform = f' transform="translate({2 * x + size} 0) scale(-1 1)"'
        if style == "sculpted" and index == 2:
            transform = f' transform="translate(0 {2 * y + size}) scale(1 -1)"'
        finder_paths = []
        for inset, span, points, opacity in layers:
            path = contour_path(points, x + inset * module, y + inset * module, span * module)
            if 0 < opacity < 1:
                shapes.append(f'<path d="{path}" fill="{fill}" fill-opacity="{opacity}"{transform}/>')
            else:
                finder_paths.append(path)
        shapes.append(f'<path d="{"".join(finder_paths)}" fill="{fill}" fill-rule="evenodd"{transform}/>')
    return "".join(shapes)


def svg_gradient_defs(
    color_mode: str,
    foreground: tuple[int, int, int],
    foreground_2: tuple[int, int, int],
    image_size: int | None = None,
) -> tuple[str, str]:
    mode = resolve_color_mode(color_mode)
    if mode == "solid":
        return "", color_to_hex(foreground)

    start_color = color_to_hex(foreground)
    end_color = color_to_hex(foreground_2)
    if mode == "square":
        return svg_square_gradient(start_color, end_color, image_size), "url(#qr-gradient)"

    if image_size is None:
        horizontal_coords = 'x1="0%" y1="0%" x2="100%" y2="0%"'
        vertical_coords = 'x1="0%" y1="0%" x2="0%" y2="100%"'
        radial_coords = 'cx="50%" cy="50%" r="70%"'
        gradient_units = ""
    else:
        midpoint = trim_number(image_size / 2)
        horizontal_coords = f'x1="0" y1="0" x2="{image_size}" y2="0"'
        vertical_coords = f'x1="0" y1="0" x2="0" y2="{image_size}"'
        radial_coords = (
            f'cx="{midpoint}" cy="{midpoint}" '
            f'r="{trim_number(image_size * 0.7)}"'
        )
        gradient_units = ' gradientUnits="userSpaceOnUse"'

    if mode == "horizontal":
        gradient = f'<linearGradient id="qr-gradient" {horizontal_coords}{gradient_units}>'
    elif mode == "vertical":
        gradient = f'<linearGradient id="qr-gradient" {vertical_coords}{gradient_units}>'
    else:
        gradient = f'<radialGradient id="qr-gradient" {radial_coords}{gradient_units}>'

    tag_name = "radialGradient" if mode == "radial" else "linearGradient"
    defs = (
        f"<defs>{gradient}"
        f'<stop offset="0%" stop-color="{start_color}"/>'
        f'<stop offset="100%" stop-color="{end_color}"/>'
        f"</{tag_name}></defs>"
    )
    return defs, "url(#qr-gradient)"


def svg_square_gradient(start_color: str, end_color: str, image_size: int | None) -> str:
    size = 1 if image_size is None else image_size
    units = "objectBoundingBox" if image_size is None else "userSpaceOnUse"
    # Overlap the four wedges slightly to avoid antialiasing gaps along their diagonals.
    wedges = "".join(
        f'<path d="M-.002 0H1.002L.5 .502Z" fill="url(#qr-square-side)" '
        f'transform="rotate({angle} .5 .5)"/>'
        for angle in (0, 90, 180, 270)
    )
    return (
        '<defs><linearGradient id="qr-square-side" gradientUnits="userSpaceOnUse" '
        'x1="0" y1=".5" x2="0" y2="0">'
        f'<stop offset="0" stop-color="{start_color}"/>'
        f'<stop offset="1" stop-color="{end_color}"/></linearGradient>'
        f'<pattern id="qr-gradient" patternUnits="{units}" width="{size}" height="{size}" '
        f'viewBox="0 0 1 1">{wedges}</pattern></defs>'
    )


def module_position(row: int, col: int, border: int, box_size: int) -> tuple[int, int]:
    return (col + border) * box_size, (row + border) * box_size


def artistic_module_tiles(matrix, style, logo_box):
    protected = function_modules(matrix.version)
    # Style dark function cells like data, while keeping light function cells and the finders clear.
    reserved = tuple(
        tuple(cell and (not matrix.modules[row][col] or is_eye_module(row, col, matrix.modules_count))
              for col, cell in enumerate(cells))
        for row, cells in enumerate(protected)
    )
    if logo_box is not None:
        # Reserve entire logo cells, including white ones that could receive a curved join.
        left, top, right, bottom = logo_box
        step, border = matrix.box_size, matrix.border
        columns = range(left // step - border, (right - 1) // step - border + 1)
        rows = range(top // step - border, (bottom - 1) // step - border + 1)
        reserved = tuple(
            tuple(cell or (row in rows and col in columns) for col, cell in enumerate(cells))
            for row, cells in enumerate(reserved)
        )
    yield from pattern_tiles(style, matrix.modules, reserved)


def draw_module_tiles(image, matrix, tiles):
    box_size = matrix.box_size
    size = 4 * box_size
    masks = {}
    for row, col, parts in tiles:
        if parts not in masks:
            mask = Image.new("L", (size, size), 255)
            draw = ImageDraw.Draw(mask)
            for points in parts:
                draw.polygon(positioned(points, size=size - 1), fill=0)
            masks[parts] = mask.resize((box_size, box_size), Image.Resampling.LANCZOS)
        image.paste(masks[parts], module_position(row, col, matrix.border, box_size))


def relative_polygon_path(points, size):
    # Store cell-sized offsets so dense exports don't repeat long absolute coordinates.
    vertices = [(round(x * size), round(y * size)) for x, y in points]
    deltas = [
        f"{trim_number((x - previous_x) / 100)},{trim_number((y - previous_y) / 100)}"
        for (previous_x, previous_y), (x, y) in zip(vertices, vertices[1:])
    ]
    x, y = vertices[0]
    return f"m{trim_number(x / 100)},{trim_number(y / 100)}l{' '.join(deltas)}z"


def svg_module_tiles(matrix, tiles, fill):
    paths = []
    tile_paths = {}
    size = matrix.box_size
    for row, col, parts in tiles:
        if parts not in tile_paths:
            tile_paths[parts] = [relative_polygon_path(points, size) for points in parts]
        x, y = module_position(row, col, matrix.border, size)
        paths.extend(f"M{x},{y}{path}" for path in tile_paths[parts])
    return svg_path_element(paths, fill)


def is_styled_module(
    style_grid: list[list[str | None]],
    row: int,
    col: int,
    style: str,
) -> bool:
    return (
        0 <= row < len(style_grid)
        and 0 <= col < len(style_grid[row])
        and style_grid[row][col] == style
    )


def svg_path_element(path_data: list[str], fill: str) -> list[str]:
    if not path_data:
        return []

    return [f'<path d="{"".join(path_data)}" fill="{fill}"/>']


def svg_rect(
    x: float | int,
    y: float | int,
    width: float | int,
    height: float | int,
    fill: str,
    *,
    radius: float | int = 0,
) -> str:
    radius_attributes = ""
    if radius:
        radius_attributes = (
            f' rx="{trim_number(radius)}" ry="{trim_number(radius)}"'
        )

    return (
        f'<rect x="{trim_number(x)}" y="{trim_number(y)}" '
        f'width="{trim_number(width)}" height="{trim_number(height)}"'
        f'{radius_attributes} fill="{fill}"/>'
    )


def svg_square_runs(
    style_grid: list[list[str | None]],
    border: int,
    box_size: int,
    fill: str,
) -> list[str]:
    path_data = []
    module_count = len(style_grid)
    for row in range(module_count):
        col = 0
        while col < module_count:
            if style_grid[row][col] != "square":
                col += 1
                continue

            start_col = col
            while col < module_count and style_grid[row][col] == "square":
                col += 1

            x, y = module_position(row, start_col, border, box_size)
            width = (col - start_col) * box_size
            right = x + width
            bottom = y + box_size
            path_data.append(
                f"M{trim_number(x)},{trim_number(y)}"
                f"H{trim_number(right)}V{trim_number(bottom)}"
                f"H{trim_number(x)}z"
            )

    return svg_path_element(path_data, fill)


def svg_rounded_module_path(
    style_grid: list[list[str | None]],
    row: int,
    col: int,
    border: int,
    box_size: int,
) -> str:
    x, y = module_position(row, col, border, box_size)
    right = x + box_size
    bottom = y + box_size
    radius = box_size * SVG_ROUNDED_RADIUS_RATIO

    has_north = is_styled_module(style_grid, row - 1, col, "rounded")
    has_east = is_styled_module(style_grid, row, col + 1, "rounded")
    has_south = is_styled_module(style_grid, row + 1, col, "rounded")
    has_west = is_styled_module(style_grid, row, col - 1, "rounded")

    round_nw = not has_north and not has_west
    round_ne = not has_north and not has_east
    round_se = not has_south and not has_east
    round_sw = not has_south and not has_west

    top_left_x = x + radius if round_nw else x
    top_right_x = right - radius if round_ne else right
    right_top_y = y + radius if round_ne else y
    right_bottom_y = bottom - radius if round_se else bottom
    bottom_right_x = right - radius if round_se else right
    bottom_left_x = x + radius if round_sw else x
    left_bottom_y = bottom - radius if round_sw else bottom
    left_top_y = y + radius if round_nw else y

    parts = [
        f"M{trim_number(top_left_x)},{trim_number(y)}",
        f"L{trim_number(top_right_x)},{trim_number(y)}",
    ]
    if round_ne:
        parts.append(
            f"Q{trim_number(right)},{trim_number(y)} "
            f"{trim_number(right)},{trim_number(right_top_y)}"
        )
    else:
        parts.append(f"L{trim_number(right)},{trim_number(y)}")

    parts.append(f"L{trim_number(right)},{trim_number(right_bottom_y)}")
    if round_se:
        parts.append(
            f"Q{trim_number(right)},{trim_number(bottom)} "
            f"{trim_number(bottom_right_x)},{trim_number(bottom)}"
        )
    else:
        parts.append(f"L{trim_number(right)},{trim_number(bottom)}")

    parts.append(f"L{trim_number(bottom_left_x)},{trim_number(bottom)}")
    if round_sw:
        parts.append(
            f"Q{trim_number(x)},{trim_number(bottom)} "
            f"{trim_number(x)},{trim_number(left_bottom_y)}"
        )
    else:
        parts.append(f"L{trim_number(x)},{trim_number(bottom)}")

    parts.append(f"L{trim_number(x)},{trim_number(left_top_y)}")
    if round_nw:
        parts.append(
            f"Q{trim_number(x)},{trim_number(y)} "
            f"{trim_number(top_left_x)},{trim_number(y)}"
        )
    else:
        parts.append(f"L{trim_number(x)},{trim_number(y)}")

    parts.append("z")
    return "".join(parts)


def svg_rounded_modules(
    style_grid: list[list[str | None]],
    border: int,
    box_size: int,
    fill: str,
) -> list[str]:
    path_data = []
    for row, module_row in enumerate(style_grid):
        for col, style in enumerate(module_row):
            if style == "rounded":
                path_data.append(svg_rounded_module_path(style_grid, row, col, border, box_size))

    return svg_path_element(path_data, fill)


def svg_vertical_runs(
    style_grid: list[list[str | None]],
    border: int,
    box_size: int,
    fill: str,
) -> list[str]:
    shapes = []
    module_count = len(style_grid)
    width = box_size * SVG_BAR_RATIO
    delta = (box_size - width) / 2
    radius = width / 2

    for col in range(module_count):
        row = 0
        while row < module_count:
            if style_grid[row][col] != "vertical":
                row += 1
                continue

            start_row = row
            while row < module_count and style_grid[row][col] == "vertical":
                row += 1

            x, y = module_position(start_row, col, border, box_size)
            height = (row - start_row) * box_size
            shapes.append(
                svg_rect(x + delta, y, width, height, fill, radius=radius)
            )

    return shapes


def svg_horizontal_runs(
    style_grid: list[list[str | None]],
    border: int,
    box_size: int,
    fill: str,
) -> list[str]:
    shapes = []
    module_count = len(style_grid)
    height = box_size * SVG_BAR_RATIO
    delta = (box_size - height) / 2
    radius = height / 2

    for row in range(module_count):
        col = 0
        while col < module_count:
            if style_grid[row][col] != "horizontal":
                col += 1
                continue

            start_col = col
            while col < module_count and style_grid[row][col] == "horizontal":
                col += 1

            x, y = module_position(row, start_col, border, box_size)
            width = (col - start_col) * box_size
            shapes.append(
                svg_rect(x, y + delta, width, height, fill, radius=radius)
            )

    return shapes


def svg_unit_modules(
    style_grid: list[list[str | None]],
    border: int,
    box_size: int,
    fill: str,
) -> list[str]:
    shapes = []
    for row, module_row in enumerate(style_grid):
        for col, style in enumerate(module_row):
            if style not in {"circle", "gapped"} and style not in DECORATIVE_SHAPES:
                continue

            x, y = module_position(row, col, border, box_size)
            shapes.append(svg_shape(style, x, y, box_size, fill))

    return shapes


def svg_connected_modules(style_grid, border, box_size, fill):
    paths = []
    for row, module_row in enumerate(style_grid):
        for col, style in enumerate(module_row):
            if style not in CONNECTED_SHAPES:
                continue
            neighbors = [
                0 <= r < len(style_grid) and 0 <= c < len(module_row) and style_grid[r][c] is not None
                for r, c in ((row - 1, col), (row, col + 1), (row + 1, col), (row, col - 1))
            ]
            x, y = module_position(row, col, border, box_size)
            paths.append(contour_path(connected_contour(style, *neighbors), x, y, box_size))
    return svg_path_element(paths, fill)


def svg_shapes_from_grid(
    style_grid: list[list[str | None]],
    border: int,
    box_size: int,
    fill: str,
) -> list[str]:
    return [
        *svg_square_runs(style_grid, border, box_size, fill),
        *svg_rounded_modules(style_grid, border, box_size, fill),
        *svg_vertical_runs(style_grid, border, box_size, fill),
        *svg_horizontal_runs(style_grid, border, box_size, fill),
        *svg_connected_modules(style_grid, border, box_size, fill),
        *svg_unit_modules(style_grid, border, box_size, fill),
    ]


def svg_shape(style: str, x: int, y: int, box_size: int, fill: str) -> str:
    if style in DECORATIVE_SHAPES:
        points = " ".join(f"{trim_number(px)},{trim_number(py)}" for px, py in polygon_points(style, x, y, box_size))
        return f'<polygon points="{points}" fill="{fill}"/>'

    if style == "circle":
        radius = box_size / 2
        return (
            f'<circle cx="{trim_number(x + radius)}" cy="{trim_number(y + radius)}" '
            f'r="{trim_number(radius)}" fill="{fill}"/>'
        )

    if style == "gapped":
        size = box_size * SVG_GAPPED_RATIO
        delta = (box_size - size) / 2
        return (
            f'<rect x="{trim_number(x + delta)}" y="{trim_number(y + delta)}" '
            f'width="{trim_number(size)}" height="{trim_number(size)}" fill="{fill}"/>'
        )

    if style == "rounded":
        radius = box_size * 0.32
        return (
            f'<rect x="{x}" y="{y}" width="{box_size}" height="{box_size}" '
            f'rx="{trim_number(radius)}" ry="{trim_number(radius)}" fill="{fill}"/>'
        )

    if style == "vertical":
        width = box_size * SVG_BAR_RATIO
        delta = (box_size - width) / 2
        radius = width / 2
        return (
            f'<rect x="{trim_number(x + delta)}" y="{y}" '
            f'width="{trim_number(width)}" height="{box_size}" '
            f'rx="{trim_number(radius)}" ry="{trim_number(radius)}" fill="{fill}"/>'
        )

    if style == "horizontal":
        height = box_size * SVG_BAR_RATIO
        delta = (box_size - height) / 2
        radius = height / 2
        return (
            f'<rect x="{x}" y="{trim_number(y + delta)}" '
            f'width="{box_size}" height="{trim_number(height)}" '
            f'rx="{trim_number(radius)}" ry="{trim_number(radius)}" fill="{fill}"/>'
        )

    return f'<rect x="{x}" y="{y}" width="{box_size}" height="{box_size}" fill="{fill}"/>'


def logo_to_data_uri(logo: Image.Image) -> str:
    buffer = io.BytesIO()
    logo.save(buffer, format="PNG")
    encoded = b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
