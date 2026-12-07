import io

import pytest
import qrcode
import resvg_py
import zxingcpp
from PIL import Image

from qr_code.export import prepare_qr
from qr_code.frame_text import FONT_PATH, FRAME_FONTS
from qr_code.frames import FRAME_TEMPLATES
from qr_code.module_patterns import MODULE_PATTERNS
from qr_code.options import MAX_PNG_DIMENSION
from qr_code.payload import build_qr_payload
from qr_code.rendering import artistic_module_tiles, function_modules, svg_gradient_defs
from qr_code.service import generate_qr_file, generate_qr_png
from qr_code.shapes import CONNECTED_SHAPES, DECORATIVE_EYES, DECORATIVE_SHAPES, FINDER_SHAPES


def open_qr(text, output_format, quality="medium", **options):
    image, _, _ = generate_qr_file(text, output_format=output_format, quality=quality, **options)
    if output_format == "svg":
        image = resvg_py.svg_to_bytes(svg_string=image.decode("utf-8"))
    return Image.open(io.BytesIO(image)).convert("RGB")


def assert_decodes(image, text):
    results = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
    assert results and results[0].bytes == text.encode("utf-8")


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("frame_style", FRAME_TEMPLATES)
def test_framed_qr_decodes_with_logo_and_small_margin(output_format, frame_style):
    logo = io.BytesIO()
    Image.new("RGB", (56, 56), "#35ac62").save(logo, format="PNG")
    logo.seek(0)
    text = "https://example.org/audit"
    image = open_qr(
        text, output_format, quality="low", frame_style=frame_style, frame_text="Café à 5 €",
        border_size="small", module_style="swirl", logo_file=logo, logo_size=25,
    )
    template = FRAME_TEMPLATES[frame_style]
    assert image.height == pytest.approx(image.width * template.height / template.width, abs=1.5)
    assert_decodes(image, text)


def test_party_palette_is_fixed_and_single_color_balloons_use_the_requested_color():
    options = dict(output_format="svg", frame_color="#118A61")
    party, _, _ = generate_qr_file("QR demo", frame_style="party", **options)
    balloons, _, _ = generate_qr_file("QR demo", frame_style="balloons", **options)
    assert b"#118A61" not in party
    assert all(color in party for color in (b"#F06E78", b"#F8B84E", b"#63BFAB"))
    assert balloons.count(b'fill="#118A61"') >= 7


def test_wide_frame_respects_png_dimension_limit():
    image = open_qr("a" * 2500, "png", quality="very_high", frame_style="side_label", error_correction="low")
    assert image.width > image.height
    assert image.width <= MAX_PNG_DIMENSION


@pytest.mark.parametrize("frame_font", FRAME_FONTS)
def test_builtin_frame_fonts_render_accented_captions(frame_font):
    text = "https://example.org/audit"
    options = dict(output_format="svg", frame_style="bottom", frame_font=frame_font, quality="low")
    blank, _, _ = generate_qr_file(text, **options)
    caption, _, _ = generate_qr_file(text, frame_text="À Noël, café à 5 € — Niño", **options)
    assert caption.count(b"<path") == blank.count(b"<path") + 1
    image = Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=caption.decode()))).convert("RGB")
    assert_decodes(image, text)


def test_imported_font_matches_in_png_and_svg_and_keeps_quiet_zone():
    text = "https://example.org/audit"
    options = dict(
        frame_style="bubble", frame_text="Rendez-vous à 18 h", frame_color="#164659",
        transparent_background=True, quality="low", border_size="small",
    )
    default_svg, _, _ = generate_qr_file(text, output_format="svg", **options)
    files = []
    for output_format in ("png", "svg"):
        with (FONT_PATH / "DM-Serif-Text.ttf").open("rb") as font:
            data, _, _ = generate_qr_file(
                text, output_format=output_format, frame_font="custom", frame_font_file=font, **options,
            )
        files.append(data)
    png, svg = files
    assert svg != default_svg
    assert b"<text" not in svg and b"@font-face" not in svg
    assert "Rendez-vous".encode() not in svg
    png = Image.open(io.BytesIO(png)).convert("RGBA")
    svg_raster = Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=svg.decode()))).convert("RGBA")
    assert png.getpixel((0, 0))[3] == 0
    caption_area = (0, 0, png.width, png.width // 8)
    assert png.crop(caption_area).tobytes() == svg_raster.crop(caption_area).tobytes()
    matrix = prepare_qr(text, None, framed=True, quality="low", border_size="small").matrix
    assert matrix.border == 4
    qr_size = (matrix.modules_count + 2 * matrix.border) * matrix.box_size
    frame = FRAME_TEMPLATES["bubble"]
    x, y = round(18 * qr_size / 300), round(frame.qr_top * qr_size / 300)
    assert png.getpixel((x + qr_size // 2, y + 39)) == (255, 255, 255, 255)
    white = Image.new("RGBA", png.size, "white")
    white.alpha_composite(png)
    assert_decodes(white.convert("RGB"), text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("payload", [
    {"text": "https://example.org/audit"},
    {"qr_type": "wifi", "wifi_ssid": " Demo ", "wifi_password": " secret "},
    {"qr_type": "email", "email_to": "demo@example.org", "email_subject": "Two words"},
    {"qr_type": "phone", "phone_number": "+33 6 12 34 56 78"},
    {"qr_type": "sms", "sms_number": "+33 6 12 34 56 78", "sms_message": "Bonjour !"},
    {"qr_type": "contact", "contact_first_name": "Chloé", "contact_last_name": "Martin"},
    {"qr_type": "location", "location_latitude": 0, "location_longitude": "2,35"},
], ids=["text", "wifi", "email", "phone", "sms", "contact", "location"])
def test_standard_exports_decode(output_format, payload):
    text = build_qr_payload(payload)
    assert_decodes(open_qr(text, output_format), text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("shape", ["square", "rounded", "circle", "gapped", "vertical", "horizontal"])
@pytest.mark.parametrize("eyes", ["match", "circle"])
def test_decorative_modules_with_custom_eyes_decode(output_format, shape, eyes):
    text = "https://example.org/audit"
    image = open_qr(text, output_format, module_style=shape, eye_style=eyes)
    assert_decodes(image, text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("mode", ["horizontal", "vertical", "radial", "square"])
def test_gradient_qr_decodes(output_format, mode):
    text = "https://example.org/audit"
    assert_decodes(open_qr(text, output_format, color_mode=mode), text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
def test_large_logo_stays_clear_of_circular_eyes_in_small_codes(output_format):
    logo = io.BytesIO()
    Image.new("RGB", (56, 56), "#35ac62").save(logo, format="PNG")
    logo.seek(0)
    text = "QR demo"
    image = open_qr(text, output_format, eye_style="circle", logo_file=logo, logo_size=30)
    assert_decodes(image, text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("style", DECORATIVE_SHAPES | CONNECTED_SHAPES | MODULE_PATTERNS)
@pytest.mark.parametrize("with_logo", [False, True])
def test_new_shapes_decode_at_low_resolution(output_format, style, with_logo):
    logo = None
    if with_logo:
        logo = io.BytesIO()
        Image.new("RGB", (350, 350), "#35ac62").save(logo, format="PNG")
        logo.seek(0)
    text = "https://example.org/audit"
    image = open_qr(
        text, output_format, quality="low", module_style=style,
        eye_style=style if style in DECORATIVE_EYES or style in FINDER_SHAPES else "square",
        logo_file=logo, logo_size=30,
    )
    assert_decodes(image, text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("style", ["heart", "swirl", "sparkle"])
def test_timing_and_alignment_modules_use_the_selected_shape(output_format, style):
    text = "https://example.org/audit"
    options = dict(quality="low", module_style=style)
    matrix = prepare_qr(text, None, **options).matrix
    image = open_qr(text, output_format, **options)
    protected = function_modules(matrix.version)

    def neighbors(row, col):
        return tuple(
            0 <= y < matrix.modules_count and 0 <= x < matrix.modules_count and matrix.modules[y][x]
            for y, x in ((row - 1, col), (row, col + 1), (row + 1, col), (row, col - 1))
        )

    def module_pixels(row, col):
        step = matrix.box_size
        x, y = (col + matrix.border) * step, (row + matrix.border) * step
        return image.crop((x, y, x + step, y + step)).tobytes()

    alignment = qrcode.util.pattern_position(matrix.version)[-1]
    for row, col in ((6, 8), (alignment, alignment), (alignment - 2, alignment - 2)):
        adjacent = neighbors(row, col)
        data_row, data_col = next(
            (y, x) for y, cells in enumerate(matrix.modules) for x, active in enumerate(cells)
            if active and not protected[y][x] and neighbors(y, x) == adjacent
        )
        assert module_pixels(row, col) == module_pixels(data_row, data_col)
    assert_decodes(image.resize((220, 220), Image.Resampling.LANCZOS), text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("module_style,eye_style", [("star", "heart"), ("ellipse", "sculpted")])
def test_large_logo_preserves_the_center_alignment_pattern(output_format, module_style, eye_style):
    logo = io.BytesIO()
    Image.new("RGB", (350, 350), "#35ac62").save(logo, format="PNG")
    logo.seek(0)
    # This payload with high error correction produces a version 10 QR.
    text = "abcdefghij-" * 10
    image = open_qr(
        text, output_format, quality="low", module_style=module_style,
        eye_style=eye_style, logo_file=logo, logo_size=30,
    )
    assert image.width == 650
    center = image.width // 2
    for row in range(-2, 3):
        for col in range(-2, 3):
            expected_dark = max(abs(row), abs(col)) in {0, 2}
            red, green, blue = image.getpixel((center + col * 10, center + row * 10))
            assert (max(red, green, blue) < 128) if expected_dark else (min(red, green, blue) > 240)
    assert (53, 172, 98) in image.get_flattened_data()
    assert_decodes(image, text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("module_style,eye_style,eye_center", [
    ("swirl", "sculpted", "pinwheel"),
    ("swirl", "round_window", "bars"),
    ("swirl", "round_window", "bars_horizontal"),
    ("faceted", "scalloped", "saltire"),
    ("swirl", "round_window", "cross"),
    ("swirl", "soft_slash", "heart"),
    ("heart", "soft_top", "soft_square"),
    ("heart", "soft_right", "rounded_corner"),
    ("heart", "soft_bottom", "leaf"),
    ("heart", "soft_left", "beaded"),
    ("heart", "slanted", "slanted"),
    ("heart", "concave", "concave"),
    ("heart", "beaded", "dot_grid"),
    ("heart", "round_window", "diamond"),
    ("heart", "square", "star"),
    ("heart", "circle", "flower"),
])
def test_independent_finder_outlines_and_centers_decode_with_logo(output_format, module_style, eye_style, eye_center):
    logo = io.BytesIO()
    Image.new("RGB", (350, 350), "#35ac62").save(logo, format="PNG")
    logo.seek(0)
    text = "abcdefghij-" * 10
    image = open_qr(
        text, output_format, quality="low", module_style=module_style,
        eye_style=eye_style, eye_center=eye_center, logo_file=logo, logo_size=30,
    )
    assert (53, 172, 98) in image.get_flattened_data()
    assert_decodes(image, text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("removed,replacement", [
    ("sculpted", "swirl"), ("arabesque", "swirl"), ("notched", "square"), ("fine_dots", "circle"),
])
def test_legacy_module_styles_resolve_to_their_replacements(output_format, removed, replacement):
    options = dict(output_format=output_format, eye_style="sculpted")
    legacy, _, _ = generate_qr_file("Saved style", module_style=removed, **options)
    current, _, _ = generate_qr_file("Saved style", module_style=replacement, **options)
    assert legacy == current


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize("center", ["bars", "bars_horizontal"])
@pytest.mark.parametrize("outline,text", [("square", "QR demo"), ("angular", "abcdefghij-" * 10)])
def test_finder_bars_decode_at_small_size(output_format, center, outline, text):
    image = open_qr(text, output_format, quality="low", eye_style=outline, eye_center=center)
    assert_decodes(image, text)
    assert_decodes(image.resize((220, 220), Image.Resampling.LANCZOS), text)


def test_linked_modules_leave_white_logo_cells_clear():
    matrix = qrcode.QRCode(version=1, box_size=10, border=4)
    matrix.make(fit=False)
    matrix.modules = [[False] * matrix.modules_count for _ in range(matrix.modules_count)]
    for row, col in ((9, 10), (9, 11), (10, 11)):
        matrix.modules[row][col] = True

    plain = {(row, col) for row, col, _ in artistic_module_tiles(matrix, "ellipse", None)}
    with_logo = {(row, col) for row, col, _ in artistic_module_tiles(matrix, "ellipse", (144, 144, 146, 146))}
    assert (10, 10) in plain
    assert (10, 10) not in with_logo


def test_svg_square_gradient_has_square_contours():
    defs, fill = svg_gradient_defs("square", (0, 0, 0), (255, 0, 0), 80)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80">'
        f'{defs}<rect width="80" height="80" fill="{fill}"/></svg>'
    )
    png = resvg_py.svg_to_bytes(svg_string=svg)
    image = Image.open(io.BytesIO(png)).convert("RGB")
    assert abs(image.getpixel((10, 15))[0] - image.getpixel((10, 40))[0]) <= 2
    assert image.getpixel((10, 40))[0] > image.getpixel((30, 40))[0]


def test_dense_png_respects_dimension_limit():
    text = "a" * 2500
    low = generate_qr_png(text, error_correction="low", quality="low")
    total_modules = Image.open(io.BytesIO(low)).width // 10
    png = generate_qr_png(text, error_correction="low", quality="very_high")
    width, height = Image.open(io.BytesIO(png)).size
    assert width == height == MAX_PNG_DIMENSION // total_modules * total_modules
