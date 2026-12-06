import io

import pytest
import resvg_py
import zxingcpp
from PIL import Image

from qr_code.options import MAX_PNG_DIMENSION
from qr_code.payload import build_qr_payload
from qr_code.rendering import svg_gradient_defs
from qr_code.service import generate_qr_file, generate_qr_png
from qr_code.shapes import DECORATIVE_EYES, DECORATIVE_SHAPES


def open_qr(text, output_format, quality="medium", **options):
    image, _, _ = generate_qr_file(text, output_format=output_format, quality=quality, **options)
    if output_format == "svg":
        image = resvg_py.svg_to_bytes(svg_string=image.decode("utf-8"))
    return Image.open(io.BytesIO(image)).convert("RGB")


def assert_decodes(image, text):
    results = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
    assert results and results[0].bytes == text.encode("utf-8")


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
@pytest.mark.parametrize("style", DECORATIVE_SHAPES)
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
        eye_style=style if style in DECORATIVE_EYES else "square",
        logo_file=logo, logo_size=30,
    )
    assert_decodes(image, text)


@pytest.mark.parametrize("output_format", ["png", "svg"])
def test_large_logo_preserves_the_center_alignment_pattern(output_format):
    logo = io.BytesIO()
    Image.new("RGB", (350, 350), "#35ac62").save(logo, format="PNG")
    logo.seek(0)
    # This payload with high error correction produces a version 10 QR.
    text = "abcdefghij-" * 10
    image = open_qr(
        text, output_format, quality="low", module_style="star",
        eye_style="heart", logo_file=logo, logo_size=30,
    )
    assert image.width == 650
    center = image.width // 2
    for row in range(-2, 3):
        for col in range(-2, 3):
            expected = 0 if max(abs(row), abs(col)) in {0, 2} else 255
            assert image.getpixel((center + col * 10, center + row * 10)) == (expected,) * 3
    assert (53, 172, 98) in image.get_flattened_data()
    assert_decodes(image, text)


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
