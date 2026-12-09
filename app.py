from __future__ import annotations

import io
import os
import sys
from functools import cache
from http import HTTPStatus
from pathlib import Path
from threading import BoundedSemaphore
from zipfile import ZipFile
from zoneinfo import available_timezones

from bootstrap import ensure_project_interpreter

if __name__ == "__main__":
    ensure_project_interpreter()

from flask import Flask, abort, jsonify, render_template, request, send_file, send_from_directory
from markupsafe import Markup
from werkzeug.exceptions import RequestEntityTooLarge

from qr_code.frame_text import FRAME_FONT_GROUPS, FRAME_FONTS, MAX_FRAME_FONT_BYTES, MAX_FRAME_TEXT, caption_svg
from qr_code.frames import DEFAULT_FRAME_COLOR, FRAME_TEMPLATES, frame_sample
from qr_code.module_patterns import MODULE_PATTERNS, pattern_sample_path
from qr_code.options import MODULE_STYLE_ALIASES, normalize_hex_color
from qr_code.palette import suggest_palettes
from qr_code.payload import build_qr_payload
from qr_code.rendering import svg_shapes_from_grid
from qr_code.service import QRCodeRequestError, build_download_name, generate_qr_file
from qr_code.shape_catalog import CENTER_CHOICES, MODULE_CHOICES, OUTLINE_CHOICES
from qr_code.shapes import (
    CENTER_SUPPORT_OPACITY, CENTER_SUPPORTS, CENTER_SHAPES, FINDER_SHAPES,
    contour_path, finder_outline_sample_path,
)

MAX_REQUEST_BYTES = 3 * 1024 * 1024
DEFAULT_CONCURRENT_RENDERS = 2
GOOGLE_VERIFICATION_FILE = "google79a75c563a2fb2c4.html"
PUBLIC_SITE_ORIGIN = "https://www.qrcode.pixellabo.fr"
MAP_TILE_ORIGIN = "https://tile.openstreetmap.org"
PLACE_SEARCH_ORIGIN = "https://photon.komoot.io"
ADDRESS_SEARCH_ORIGIN = "https://data.geopf.fr"
LEGAL_LANGUAGES = ("fr", "en", "es")
MODULE_SAMPLE_ROWS = ("111", "101", "011")
LINKED_SAMPLE_ROWS = ("1101", "1110", "0010", "1011")
DETAILED_MODULE_SAMPLES = {"rounded_clusters", "faceted", "ribbon", "ellipse"}


@cache
def emoji_artwork(path: Path) -> ZipFile:
    return ZipFile(path)


def module_sample(style):
    if style in MODULE_PATTERNS:
        rows = LINKED_SAMPLE_ROWS if style in DETAILED_MODULE_SAMPLES else MODULE_SAMPLE_ROWS
        return Markup(f'<path d="{pattern_sample_path(style, rows)}"/>')
    grid = [[style if cell == "1" else None for cell in row] for row in MODULE_SAMPLE_ROWS]
    return Markup("".join(svg_shapes_from_grid(grid, 0, 100, "currentColor")))


MODULE_SAMPLES = {style: module_sample(style) for style, _, _ in MODULE_CHOICES}
FINDER_SAMPLES = {
    style: finder_outline_sample_path(style) for style in ("square", "rounded", "circle", *FINDER_SHAPES)
}
CENTER_SAMPLES = {style: "".join(map(contour_path, parts)) for style, parts in CENTER_SHAPES.items()}
CENTER_SUPPORT_SAMPLES = {style: contour_path(points) for style, points in CENTER_SUPPORTS.items()}
FRAME_CHOICES = (
    ("none", "frame.none", "Aucun cadre"),
    *((key, f"frame.{key}", template.label) for key, template in FRAME_TEMPLATES.items()),
)
FRAME_SAMPLES = {style: Markup(frame_sample(template)) for style, template in FRAME_TEMPLATES.items()}
FONT_SAMPLES = {
    key: caption_svg(name, key, None, (1, 0, 238, 32), "#222222", align_left=True)
    for key, name in FRAME_FONTS.items()
}


def get_runtime_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))

    return Path(__file__).resolve().parent


def create_app(*, max_concurrent_renders: int = DEFAULT_CONCURRENT_RENDERS) -> Flask:
    if max_concurrent_renders < 1:
        raise ValueError("At least one concurrent render must be allowed.")

    runtime_root = get_runtime_root()
    try:
        revision = (runtime_root / "tmp" / "revision").read_text(encoding="ascii").strip()
    except FileNotFoundError:
        revision = ""
    app = Flask(
        __name__,
        template_folder=str(runtime_root / "templates"),
        static_folder=str(runtime_root / "static"),
    )
    app.config.from_mapping(
        MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
        PRIVACY_CONTROLLER_NAME=os.environ.get("PRIVACY_CONTROLLER_NAME", "").strip(),
        PRIVACY_CONTACT_EMAIL=os.environ.get("PRIVACY_CONTACT_EMAIL", "").strip(),
    )
    render_slots = BoundedSemaphore(max_concurrent_renders)
    event_timezones = sorted(available_timezones() - {"UTC"})

    @app.get("/")
    def index(native_error="", native_text="") -> str:
        return render_template(
            "index.html", module_choices=MODULE_CHOICES, outline_choices=OUTLINE_CHOICES, center_choices=CENTER_CHOICES,
            module_aliases=MODULE_STYLE_ALIASES, module_samples=MODULE_SAMPLES,
            finder_samples=FINDER_SAMPLES, center_samples=CENTER_SAMPLES,
            center_supports=CENTER_SUPPORT_SAMPLES, center_support_opacity=CENTER_SUPPORT_OPACITY,
            frame_choices=FRAME_CHOICES, frame_templates=FRAME_TEMPLATES, frame_samples=FRAME_SAMPLES,
            frame_font_groups=FRAME_FONT_GROUPS,
            frame_color=DEFAULT_FRAME_COLOR,
            max_frame_text=MAX_FRAME_TEXT, max_frame_font_bytes=MAX_FRAME_FONT_BYTES,
            map_tiles=f"{MAP_TILE_ORIGIN}/{{z}}/{{x}}/{{y}}.png",
            place_search=f"{PLACE_SEARCH_ORIGIN}/api/",
            address_search=f"{ADDRESS_SEARCH_ORIGIN}/geocodage/completion/",
            event_timezones=event_timezones, native_error=native_error, native_text=native_text,
        )

    def qr_error(message, status, native_message="", *, retry_after=None):
        prefers_html = request.accept_mimetypes["text/html"] > request.accept_mimetypes["application/json"]
        if prefers_html and not request.is_json and native_message:
            text = request.form.get("text", "") if status == HTTPStatus.BAD_REQUEST else ""
            response = app.make_response((index(native_message, text), status))
        else:
            response = app.make_response((jsonify({"error": message}), status))
        if retry_after:
            response.headers["Retry-After"] = retry_after
        return response

    @app.get("/frame-font-sample/<style>.svg")
    def frame_font_sample(style):
        if style not in FONT_SAMPLES:
            abort(404)
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 32">{FONT_SAMPLES[style]}</svg>'
        return app.response_class(svg, mimetype="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/emoji-art/<key>.svg")
    def emoji_image(key):
        try:
            svg = emoji_artwork(runtime_root / "static" / "logos" / "twemoji.zip").read(f"{key}.svg")
        except KeyError:
            abort(404)
        return app.response_class(svg, mimetype="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/mentions-legales", defaults={"language": "fr"})
    @app.get("/mentions-legales/<any(en,es):language>")
    def legal_page(language: str) -> str:
        return render_template(
            f"legal/{language}.html",
            legal_language=language,
            legal_languages=LEGAL_LANGUAGES,
            public_site_origin=PUBLIC_SITE_ORIGIN,
            privacy_controller=app.config["PRIVACY_CONTROLLER_NAME"],
            privacy_email=app.config["PRIVACY_CONTACT_EMAIL"],
        )

    @app.get(f"/{GOOGLE_VERIFICATION_FILE}")
    def google_verification():
        return send_from_directory(runtime_root, GOOGLE_VERIFICATION_FILE)

    @app.get("/health")
    def health():
        data = {"status": "ok"}
        if revision:
            data["revision"] = revision
        return jsonify(data), HTTPStatus.OK

    @app.errorhandler(RequestEntityTooLarge)
    def request_entity_too_large(_error):
        return qr_error(
            "Request or form field is too large.",
            HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            "Le formulaire est trop volumineux. Raccourcissez le texte et réessayez.",
        )

    @app.after_request
    def set_response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        map_images = f" {MAP_TILE_ORIGIN}" if request.endpoint == "index" else ""
        map_search = (
            f"connect-src 'self' {ADDRESS_SEARCH_ORIGIN} {PLACE_SEARCH_ORIGIN}; "
            if request.endpoint == "index" else ""
        )
        response.headers["Content-Security-Policy"] = (
            f"default-src 'self'; img-src 'self' blob: data:{map_images}; {map_search}"
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.endpoint in {"create_qr_code", "health"}:
            response.headers["Cache-Control"] = "no-store"
            if revision:
                response.headers["X-App-Revision"] = revision
        return response

    def render_qr_response():
        if request.is_json:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                raise QRCodeRequestError("Request JSON must be an object.")
            for value in payload.values():
                if value is not None and not isinstance(value, (str, bool, int, float)):
                    raise QRCodeRequestError("QR fields must be scalar values.")
                if isinstance(value, str):
                    try:
                        value.encode("utf-8")
                    except UnicodeEncodeError as error:
                        raise QRCodeRequestError("QR fields must be valid Unicode text.") from error
        else:
            payload = request.form
        filename = payload.get("filename", "")
        logo_upload = request.files.get("logo")
        logo_file = logo_upload.stream if logo_upload and logo_upload.filename else None
        font_upload = request.files.get("frame_font_file")
        frame_font_file = font_upload.stream if font_upload and font_upload.filename else None

        qr_payload = build_qr_payload(payload)
        image_bytes, mimetype, extension = generate_qr_file(
            qr_payload,
            output_format=payload.get("output_format", ""),
            foreground_color=payload.get("foreground_color", ""),
            foreground_color_2=payload.get("foreground_color_2", ""),
            background_color=payload.get("background_color", ""),
            module_style=payload.get("module_style", ""),
            eye_style=payload.get("eye_style", ""),
            eye_center=payload.get("eye_center", ""),
            quality=payload.get("quality", ""),
            error_correction=payload.get("error_correction", ""),
            border_size=payload.get("border_size", ""),
            color_mode=payload.get("color_mode", ""),
            transparent_background=payload.get("transparent_background", ""),
            logo_size=payload.get("logo_size", ""),
            logo_file=logo_file,
            frame_style=payload.get("frame_style", "none"),
            frame_text=payload.get("frame_text", ""),
            frame_font=payload.get("frame_font", "sans"),
            frame_color=payload.get("frame_color", ""),
            frame_font_file=frame_font_file,
        )
        download_name = build_download_name(filename, extension)

        return send_file(
            io.BytesIO(image_bytes),
            mimetype=mimetype,
            as_attachment=True,
            download_name=download_name,
        )

    @app.post("/api/qr-palette")
    def suggest_qr_palette():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            abort(400)
        colors = payload.get("colors")
        transparent = payload.get("transparent", False)
        if (not isinstance(colors, list) or len(colors) not in (2, 3)
                or not all(isinstance(color, str) and len(color) == 7 for color in colors)
                or not isinstance(transparent, bool)):
            abort(400)
        try:
            palette = tuple(normalize_hex_color(color, "", "Color") for color in colors)
        except QRCodeRequestError:
            abort(400)
        return jsonify(suggest_palettes(palette, fixed_background=transparent))

    @app.post("/api/qr-code")
    def create_qr_code():
        if not render_slots.acquire(blocking=False):
            return qr_error(
                "The QR generator is busy. Please retry shortly.",
                HTTPStatus.SERVICE_UNAVAILABLE,
                "Le générateur est occupé. Réessayez dans un instant.",
                retry_after="1",
            )
        try:
            return render_qr_response()
        except QRCodeRequestError as error:
            return qr_error(
                str(error), HTTPStatus.BAD_REQUEST,
                "Vérifiez que le contenu du QR code est renseigné et essayez de le raccourcir.",
            )
        finally:
            render_slots.release()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=True,
    )
