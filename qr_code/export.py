from __future__ import annotations

import io
from dataclasses import dataclass
from typing import BinaryIO

import qrcode
from PIL import Image
from qrcode.exceptions import DataOverflowError
from qrcode.image.styles.colormasks import SolidFillColorMask

from qr_code.options import (
    DEFAULT_BACKGROUND_COLOR,
    DEFAULT_BORDER_SIZE,
    DEFAULT_COLOR_MODE,
    DEFAULT_ERROR_CORRECTION,
    DEFAULT_EYE_STYLE,
    DEFAULT_FOREGROUND_COLOR,
    DEFAULT_FOREGROUND_COLOR_2,
    DEFAULT_LOGO_SIZE_RATIO,
    DEFAULT_MODULE_STYLE,
    DEFAULT_QUALITY,
    MAX_PNG_DIMENSION,
    QRCodeRequestError,
    color_to_hex,
    contrast_ratio,
    normalize_hex_color,
    parse_bool,
    resolve_border_size,
    resolve_box_size,
    resolve_color_mode,
    resolve_error_correction,
    resolve_logo_size_ratio,
    resolve_module_style,
)
from qr_code.rendering import (
    MODULE_DRAWERS,
    ProtectedStyledPilImage,
    build_eye_drawer,
    build_module_drawer,
    clear_intersecting_modules,
    colorize_qr,
    draw_circular_eyes,
    draw_eye_cores,
    effective_eye_style,
    function_modules,
    is_eye_core,
    is_eye_module,
    load_logo_image,
    logo_to_data_uri,
    paste_logo,
    place_logo,
    svg_circular_eyes,
    svg_eye_cores,
    svg_gradient_defs,
    svg_shapes_from_grid,
)
from qr_code.shapes import DECORATIVE_SHAPES

MAX_QR_BYTES = 7089  # Maximum capacity, with numeric content and low error correction.
CAPACITY_ERROR = "Content is too long for the selected QR code settings."


@dataclass(frozen=True)
class PreparedQR:
    matrix: qrcode.QRCode
    image_size: int
    module_style: str
    eye_style: str
    color_mode: str
    foreground: tuple[int, int, int]
    foreground_2: tuple[int, int, int]
    background: tuple[int, int, int]
    transparent: bool
    logo: tuple[Image.Image, tuple[int, int, int, int]] | None


def prepare_qr(
    text: str,
    max_dimension: int | None,
    *,
    foreground_color: str = DEFAULT_FOREGROUND_COLOR,
    foreground_color_2: str = DEFAULT_FOREGROUND_COLOR_2,
    background_color: str = DEFAULT_BACKGROUND_COLOR,
    module_style: str = DEFAULT_MODULE_STYLE,
    eye_style: str = DEFAULT_EYE_STYLE,
    quality: str = DEFAULT_QUALITY,
    error_correction: str = DEFAULT_ERROR_CORRECTION,
    border_size: str = DEFAULT_BORDER_SIZE,
    color_mode: str = DEFAULT_COLOR_MODE,
    transparent_background: bool | str = False,
    logo_size: str | float | int | None = DEFAULT_LOGO_SIZE_RATIO,
    logo_file: BinaryIO | None = None,
) -> PreparedQR:
    value = "" if text is None else str(text).strip()
    if not value:
        raise QRCodeRequestError("Please enter a text or a link before generating a QR code.")
    if len(value) > MAX_QR_BYTES:
        raise QRCodeRequestError(CAPACITY_ERROR)
    try:
        data = value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise QRCodeRequestError("QR fields must be valid Unicode text.") from error
    if len(data) > MAX_QR_BYTES:
        raise QRCodeRequestError(CAPACITY_ERROR)

    foreground = normalize_hex_color(foreground_color, DEFAULT_FOREGROUND_COLOR, "QR color")
    foreground_2 = normalize_hex_color(foreground_color_2, DEFAULT_FOREGROUND_COLOR_2, "Second QR color")
    background = normalize_hex_color(background_color, DEFAULT_BACKGROUND_COLOR, "Background color")
    transparent = parse_bool(transparent_background)
    color_mode = resolve_color_mode(color_mode)
    if not transparent:
        colors = (foreground,) if color_mode == "solid" else (foreground, foreground_2)
        if any(contrast_ratio(color, background) < 3 for color in colors):
            raise QRCodeRequestError("QR color and background color need more contrast.")
        if color_mode != "solid":
            # A blend can lose contrast between two readable endpoint colors.
            ramp = (
                tuple((start * (255 - step) + end * step) // 255 for start, end in zip(foreground, foreground_2))
                for step in range(1, 255)
            )
            if any(contrast_ratio(color, background) < 3 for color in ramp):
                raise QRCodeRequestError("QR color and background color need more contrast.")

    module_style = resolve_module_style(module_style, MODULE_DRAWERS)
    eye_style = effective_eye_style(eye_style, module_style)
    box_size = resolve_box_size(quality)
    border = resolve_border_size(border_size)
    logo_ratio = resolve_logo_size_ratio(logo_size)
    logo = load_logo_image(logo_file)
    correction = resolve_error_correction(error_correction, has_logo=logo is not None)

    matrix = qrcode.QRCode(error_correction=correction, box_size=box_size, border=border)
    matrix.add_data(data)
    try:
        # qrcode 8.2 raises ValueError when no version in 1–40 fits the data.
        matrix.best_fit()
    except ValueError as error:
        raise QRCodeRequestError(CAPACITY_ERROR) from error
    try:
        matrix.make(fit=False)
    except DataOverflowError as error:
        raise QRCodeRequestError(CAPACITY_ERROR) from error

    total_modules = matrix.modules_count + 2 * border
    if max_dimension is not None:
        matrix.box_size = min(box_size, max_dimension // total_modules)
    image_size = total_modules * matrix.box_size
    prepared_logo = None
    if logo is not None:
        prepared_logo = place_logo(logo, matrix, image_size, logo_ratio)
        if prepared_logo is not None:
            clear_intersecting_modules(matrix, prepared_logo[1])

    return PreparedQR(
        matrix, image_size, module_style, eye_style, color_mode,
        foreground, foreground_2, background, transparent, prepared_logo,
    )


def generate_qr_svg(text: str, **options) -> bytes:
    qr = prepare_qr(text, None, **options)
    matrix = qr.matrix
    defs, fill = svg_gradient_defs(qr.color_mode, qr.foreground, qr.foreground_2, qr.image_size)
    background = ""
    if not qr.transparent:
        background = f'<rect width="100%" height="100%" fill="{color_to_hex(qr.background)}"/>'

    circular_eyes = qr.eye_style == "circle"
    decorative_eyes = qr.eye_style in DECORATIVE_SHAPES
    protected = function_modules(matrix.version) if qr.module_style in DECORATIVE_SHAPES else None
    style_grid = []
    for row, module_row in enumerate(matrix.modules):
        styles = []
        for col, is_active in enumerate(module_row):
            style = None
            if is_active:
                if is_eye_module(row, col, matrix.modules_count):
                    if decorative_eyes:
                        style = None if is_eye_core(row, col, matrix.modules_count) else "square"
                    else:
                        style = None if circular_eyes else qr.eye_style
                elif protected and protected[row][col]:
                    style = "square"
                else:
                    style = qr.module_style
            styles.append(style)
        style_grid.append(styles)

    shapes = svg_shapes_from_grid(style_grid, matrix.border, matrix.box_size, fill)
    eyes = svg_circular_eyes(matrix, fill) if circular_eyes else ""
    if decorative_eyes:
        eyes = svg_eye_cores(matrix, qr.eye_style, fill)
    logo_element = ""
    if qr.logo is not None:
        logo, (left, top, right, bottom) = qr.logo
        logo_element = (
            f'<image x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" '
            f'href="{logo_to_data_uri(logo)}"/>'
        )

    size = qr.image_size
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {size} {size}" role="img" aria-label="QR code">'
        f"{defs}{background}{''.join(shapes)}{eyes}{logo_element}</svg>"
    ).encode("utf-8")


def generate_qr_png(text: str, **options) -> bytes:
    qr = prepare_qr(text, MAX_PNG_DIMENSION, **options)
    circular_eyes = qr.eye_style == "circle"
    decorative_eyes = qr.eye_style in DECORATIVE_SHAPES
    eye_style = "square" if circular_eyes else qr.eye_style
    image = qr.matrix.make_image(
        image_factory=ProtectedStyledPilImage,
        protected=function_modules(qr.matrix.version) if qr.module_style in DECORATIVE_SHAPES else None,
        module_drawer=build_module_drawer(qr.module_style),
        eye_drawer=build_eye_drawer(eye_style, qr.module_style),
        color_mask=SolidFillColorMask(),
    )
    mask = image.get_image()
    if circular_eyes:
        draw_circular_eyes(mask, qr.matrix)
    if decorative_eyes:
        draw_eye_cores(mask, qr.matrix, qr.eye_style)
    output = colorize_qr(mask, qr.color_mode, qr.foreground, qr.foreground_2, qr.background, qr.transparent)
    if qr.logo is not None:
        output = paste_logo(output, *qr.logo)

    buffer = io.BytesIO()
    output.save(buffer, format="PNG")
    return buffer.getvalue()
