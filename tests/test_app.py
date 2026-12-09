import io
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from xml.etree import ElementTree

import pytest
from PIL import Image, ImageDraw

import app
from app import MAX_REQUEST_BYTES, create_app
from qr_code.frame_text import MAX_FRAME_FONT_BYTES


def build_logo_file() -> io.BytesIO:
    logo_file = io.BytesIO()
    logo = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(logo)
    draw.ellipse((18, 12, 62, 56), fill=(220, 40, 40, 255))
    draw.rectangle((36, 48, 45, 70), fill=(220, 40, 40, 255))
    logo.save(logo_file, format="PNG")
    logo_file.seek(0)
    return logo_file


@pytest.mark.parametrize("font,error", [
    (None, "Choose a TTF or OTF font for the frame."),
    (b"not a font", "Frame font must be a valid TTF or OTF file."),
    (b"\x00\x01\x00\x00", "Frame font must be a valid TTF or OTF file."),
    (b"0" * (MAX_FRAME_FONT_BYTES + 1), "Frame font must be 768 KiB or smaller."),
], ids=["missing", "invalid", "truncated", "oversized"])
def test_frame_font_upload_validation(font, error):
    client = create_app().test_client()
    data = {"text": "QR demo", "frame_style": "top", "frame_text": "Scan", "frame_font": "custom"}
    if font is not None:
        data["frame_font_file"] = (io.BytesIO(font), "type.ttf")
    result = client.post("/api/qr-code", data=data)
    assert result.status_code == 400
    assert result.get_json() == {"error": error}


def test_index_page_renders():
    client = create_app().test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"QR code personnalis" in response.data
    assert b"Importer une image" in response.data
    assert b'id="emoji-picker"' in response.data
    assert b"foreground-color-hex" in response.data
    assert b"background-color-hex" in response.data
    assert b"preview-image" in response.data
    assert b"qr-type" in response.data
    assert b"qr-fields-wifi" in response.data
    assert b"contact-first-name" in response.data
    assert b"contact-last-name" in response.data
    assert b"+33 1 23 45 67 89" in response.data
    assert b"output-format" in response.data
    assert b"eye-style" in response.data
    assert b"transparent-background" in response.data
    assert b"logo-size" in response.data
    assert b"error-correction" in response.data
    assert b"border-size" in response.data
    assert b"margin-warning" in response.data
    assert b"/static/qr-favicon.png" in response.data
    assert b"content-delight" in response.data
    assert b"contact-delight" in response.data
    assert b"wifi-delight" in response.data
    assert b"filename-delight" in response.data
    assert b"color-delight" in response.data
    assert b"reset-delight" in response.data
    assert b"language-button" in response.data
    assert b"language-menu" in response.data
    assert b"css/base.css" in response.data
    assert b"css/forms.css" in response.data
    assert b"js/language.js" in response.data
    assert b"js/i18n.js" in response.data
    assert b"js/color-utils.js" in response.data
    assert b"js/form-options.js" in response.data
    assert b"js/delight.js" in response.data
    assert b"js/preview.js" in response.data
    assert b"js/qr-api.js" in response.data
    assert b'data-language="fr"' in response.data
    assert b'data-language="en"' in response.data
    assert b'data-language="es"' in response.data
    assert b"flag--fr" in response.data
    assert b"flag--gb" in response.data
    assert b"flag--us" in response.data
    assert b"flag--es" in response.data
    assert b'href="/mentions-legales#confidentialite"' in response.data
    assert b'href="/mentions-legales"' in response.data


@pytest.mark.parametrize("language, path, title", [
    ("fr", "/mentions-legales", "Mentions légales et confidentialité"),
    ("en", "/mentions-legales/en", "Legal notice and privacy"),
    ("es", "/mentions-legales/es", "Aviso legal y privacidad"),
])
def test_legal_notice_has_localized_metadata_and_privacy_information(language, path, title):
    response = create_app().test_client().get(path)

    assert response.status_code == 200
    assert f'<html lang="{language}">' in response.text
    assert f'<title>{title} | PixelLabo</title>' in response.text
    assert f'rel="canonical" href="https://www.qrcode.pixellabo.fr{path}"' in response.text
    assert 'id="confidentialite"' in response.text
    assert '<code>qr_theme</code>' in response.text
    assert '<code>qr_language</code>' in response.text
    assert 'Chemin des Pardiaux' in response.text


def test_legal_notice_renders_configured_privacy_contact(monkeypatch):
    monkeypatch.setenv("PRIVACY_CONTROLLER_NAME", "Example & Co")
    monkeypatch.setenv("PRIVACY_CONTACT_EMAIL", "privacy@example.org")
    response = create_app().test_client().get("/mentions-legales")

    assert "Example &amp; Co" in response.text
    assert 'href="mailto:privacy@example.org"' in response.text
    assert "restent à compléter" not in response.text


@pytest.mark.parametrize("colors, color_mode, intents", [
    (["#6D83B5", "#A4B5DB"], "solid", ("foreground", "background")),
    (["#6D83B5", "#7995C1", "#A4B5DB"], "horizontal", ("foreground", "secondary", "background")),
])
def test_suggested_qr_palettes_pass_generation_and_preserve_pinned_colors(colors, color_mode, intents):
    client = create_app().test_client()
    response = client.post("/api/qr-palette", json={"colors": colors})
    assert response.status_code == 200
    suggestions = response.get_json()
    assert set(suggestions) == {"balanced", *intents}
    for index, key in enumerate(intents):
        assert suggestions[key][index] == colors[index]
    assert all(original != revised for original, revised in zip(colors, suggestions["balanced"]))

    fields = ("foreground_color", "foreground_color_2", "background_color") if len(colors) == 3 else (
        "foreground_color", "background_color",
    )
    for palette in suggestions.values():
        response = client.post("/api/qr-code", json={
            "text": "Palette test", "color_mode": color_mode, **dict(zip(fields, palette)),
        })
        assert response.status_code == 200


def test_transparent_palette_suggestions_keep_destination_fixed():
    client = create_app().test_client()
    response = client.post("/api/qr-palette", json={"colors": ["#FFFFFF", "#FFFFFF"], "transparent": True})
    assert response.status_code == 200
    suggestions = response.get_json()
    assert set(suggestions) == {"balanced"}
    assert suggestions["balanced"][0] != "#FFFFFF"
    assert suggestions["balanced"][1] == "#FFFFFF"


def test_qr_code_endpoint_returns_png_download():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        json={"text": "https://example.com", "filename": "example"},
    )

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert "attachment" in response.headers["Content-Disposition"]
    assert "example.png" in response.headers["Content-Disposition"]


def test_qr_code_endpoint_accepts_advanced_form_options():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "text": "https://example.com",
            "filename": "custom",
            "foreground_color": "#0f766e",
            "background_color": "#ffffff",
            "module_style": "rounded",
            "quality": "very_high",
            "error_correction": "quartile",
            "border_size": "standard",
        },
    )

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert Image.open(io.BytesIO(response.data)).size == (990, 990)
    assert "custom.png" in response.headers["Content-Disposition"]


def test_qr_code_endpoint_accepts_wifi_type():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "qr_type": "wifi",
            "wifi_ssid": "Demo Wi-Fi",
            "wifi_security": "WPA",
            "wifi_password": "secret",
            "filename": "wifi",
        },
    )

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert "wifi.png" in response.headers["Content-Disposition"]


def test_qr_code_endpoint_accepts_logo_upload():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "text": "https://example.com",
            "filename": "with-logo",
            "foreground_color": "#000000",
            "background_color": "#ffffff",
            "module_style": "circle",
            "logo": (build_logo_file(), "logo.png"),
        },
    )

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert "with-logo.png" in response.headers["Content-Disposition"]


def test_qr_code_endpoint_returns_svg_download():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "text": "https://example.com",
            "filename": "custom",
            "output_format": "svg",
            "foreground_color": "#000000",
            "background_color": "#ffffff",
            "module_style": "circle",
            "eye_style": "rounded",
            "color_mode": "horizontal",
        },
    )

    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
    assert response.data.startswith(b"<svg")
    assert "custom.svg" in response.headers["Content-Disposition"]


def test_qr_code_endpoint_rejects_invalid_advanced_option():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "text": "https://example.com",
            "filename": "custom",
            "foreground_color": "#ffffff",
            "background_color": "#ffffff",
        },
    )

    assert response.status_code == 400
    assert response.json == {
        "error": "QR color and background color need more contrast."
    }


def test_qr_code_endpoint_rejects_invalid_quality():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "text": "https://example.com",
            "filename": "custom",
            "quality": "ultra",
        },
    )

    assert response.status_code == 400
    assert response.json == {
        "error": "Selected QR code quality is not supported."
    }


def test_qr_code_endpoint_rejects_invalid_type():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "qr_type": "calendar",
            "filename": "custom",
        },
    )

    assert response.status_code == 400
    assert response.json == {
        "error": "Selected QR code type is not supported."
    }


def test_qr_code_endpoint_rejects_invalid_error_correction():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        data={
            "text": "https://example.com",
            "filename": "custom",
            "error_correction": "extreme",
        },
    )

    assert response.status_code == 400
    assert response.json == {
        "error": "Selected error correction level is not supported."
    }


def test_qr_code_endpoint_rejects_empty_text():
    client = create_app().test_client()

    response = client.post(
        "/api/qr-code",
        json={"text": "   ", "filename": "example"},
    )

    assert response.status_code == 400
    assert response.json == {
        "error": "Please enter a text or a link before generating a QR code."
    }


@pytest.mark.parametrize("output_format", ["png", "svg"])
@pytest.mark.parametrize(
    "background,foreground,secondary",
    [("#757575", "#000000", "#ffffff"), ("#ffffff", "#000000", "#ffffff"), ("#000000", "#bb0000", "#008000")],
)
def test_qr_code_endpoint_rejects_an_unreadable_gradient(output_format, background, foreground, secondary):
    response = create_app().test_client().post(
        "/api/qr-code",
        json={
            "text": "https://example.com",
            "output_format": output_format,
            "color_mode": "horizontal",
            "foreground_color": foreground,
            "foreground_color_2": secondary,
            "background_color": background,
        },
    )
    assert response.status_code == 400
    assert response.json == {"error": "QR color and background color need more contrast."}


@pytest.mark.parametrize("qr_type,email_field", [("email", "email_to"), ("contact", "contact_email")])
def test_qr_code_endpoint_rejects_an_invalid_email_address(qr_type, email_field):
    response = create_app().test_client().post(
        "/api/qr-code",
        json={"qr_type": qr_type, email_field: "missing-domain", "contact_first_name": "Ada", "contact_last_name": "Lovelace"},
    )
    assert response.status_code == 400
    assert response.json == {"error": "Please enter a valid email address."}


def test_health_endpoint_returns_ok():
    client = create_app().test_client()

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_release_revision_is_fixed_at_worker_startup(monkeypatch, tmp_path):
    (tmp_path / "tmp").mkdir()
    revision = tmp_path / "tmp" / "revision"
    revision.write_text("a" * 40, encoding="ascii")
    monkeypatch.setattr(app, "get_runtime_root", lambda: tmp_path)
    old_worker = create_app().test_client()
    revision.write_text("b" * 40, encoding="ascii")
    new_worker = create_app().test_client()

    assert old_worker.get("/health").json == {"status": "ok", "revision": "a" * 40}
    health = new_worker.get("/health")
    assert health.json == {"status": "ok", "revision": "b" * 40}
    assert health.headers["Cache-Control"] == "no-store"
    response = new_worker.post("/api/qr-code", json={"text": "Release check"})
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert response.headers["X-App-Revision"] == "b" * 40


@pytest.mark.parametrize("data", [b"[]", b"null", b"{broken", b'{"text": [1]}', b'{"text":"\\ud800"}'])
def test_qr_code_endpoint_rejects_invalid_json(data):
    response = create_app().test_client().post("/api/qr-code", data=data, content_type="application/json")
    assert response.status_code == 400
    assert response.is_json
    assert response.headers["Cache-Control"] == "no-store"


def test_qr_code_endpoint_returns_413_for_a_request_over_the_body_limit():
    response = create_app().test_client().post(
        "/api/qr-code", data=b" " * (MAX_REQUEST_BYTES + 1), content_type="application/json",
    )
    assert response.status_code == 413
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("output_format", ["png", "svg"])
def test_qr_code_endpoint_handles_exceeded_capacity(output_format):
    response = create_app().test_client().post(
        "/api/qr-code", json={"text": "a" * 3100, "output_format": output_format},
    )
    assert response.status_code == 400
    assert "too long" in response.json["error"]


def test_qr_code_endpoint_keeps_payload_out_of_svg_metadata_and_cache():
    client = create_app().test_client()
    response = client.post("/api/qr-code", data={"text": "dummy-private-text\x01", "output_format": "svg"})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert b"dummy-private-text" not in response.data
    assert ElementTree.fromstring(response.data).get("aria-label") == "QR code"


@pytest.mark.parametrize("size,file_format", [((24, 24), "BMP"), ((4097, 2), "PNG"), ((4096, 2048), "PNG")])
def test_qr_code_endpoint_rejects_unsupported_or_oversized_logos(size, file_format):
    upload = io.BytesIO()
    Image.new("1", size).save(upload, format=file_format)
    upload.seek(0)
    response = create_app().test_client().post(
        "/api/qr-code", data={"text": "Hello", "logo": (upload, "logo.png")},
    )
    assert response.status_code == 400
    assert "Logo" in response.json["error"]


def test_qr_code_endpoint_releases_render_slot_after_error(monkeypatch):
    entered = Event()
    finish = Event()
    app = create_app(max_concurrent_renders=1)

    def wait_then_reject(_payload):
        from qr_code.options import QRCodeRequestError

        entered.set()
        assert finish.wait(timeout=5)
        raise QRCodeRequestError("Test validation error.")

    with monkeypatch.context() as patch, ThreadPoolExecutor(max_workers=1) as pool:
        patch.setattr("app.build_qr_payload", wait_then_reject)
        pending = pool.submit(app.test_client().post, "/api/qr-code", json={"text": "One"})
        try:
            assert entered.wait(timeout=5)
            busy = app.test_client().post("/api/qr-code", json={"text": "Two"})
            assert busy.status_code == 503
            assert busy.headers["Retry-After"] == "1"
        finally:
            finish.set()
        assert pending.result(timeout=5).status_code == 400

    response = app.test_client().post("/api/qr-code", json={"text": "Three"})
    assert response.status_code == 200
