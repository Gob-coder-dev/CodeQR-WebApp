from __future__ import annotations

import io
import os
import sys
from http import HTTPStatus
from pathlib import Path
from threading import BoundedSemaphore

from bootstrap import ensure_project_interpreter

if __name__ == "__main__":
    ensure_project_interpreter()

from flask import Flask, jsonify, render_template, request, send_file, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from qr_code.payload import build_qr_payload
from qr_code.service import QRCodeRequestError, build_download_name, generate_qr_file
from qr_code.shapes import DECORATIVE_EYES, DECORATIVE_SHAPES

MAX_REQUEST_BYTES = 3 * 1024 * 1024
DEFAULT_CONCURRENT_RENDERS = 2
GOOGLE_VERIFICATION_FILE = "google79a75c563a2fb2c4.html"
PUBLIC_SITE_ORIGIN = "https://www.qrcode.pixellabo.fr"
LEGAL_LANGUAGES = ("fr", "en", "es")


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

    @app.get("/")
    def index() -> str:
        return render_template("index.html", decorative_shapes=DECORATIVE_SHAPES, decorative_eyes=DECORATIVE_EYES)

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
        return (
            jsonify({"error": "Request or form field is too large."}),
            HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
        )

    @app.after_request
    def set_response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob: data:; "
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

        qr_payload = build_qr_payload(payload)
        image_bytes, mimetype, extension = generate_qr_file(
            qr_payload,
            output_format=payload.get("output_format", ""),
            foreground_color=payload.get("foreground_color", ""),
            foreground_color_2=payload.get("foreground_color_2", ""),
            background_color=payload.get("background_color", ""),
            module_style=payload.get("module_style", ""),
            eye_style=payload.get("eye_style", ""),
            quality=payload.get("quality", ""),
            error_correction=payload.get("error_correction", ""),
            border_size=payload.get("border_size", ""),
            color_mode=payload.get("color_mode", ""),
            transparent_background=payload.get("transparent_background", ""),
            logo_size=payload.get("logo_size", ""),
            logo_file=logo_file,
        )
        download_name = build_download_name(filename, extension)

        return send_file(
            io.BytesIO(image_bytes),
            mimetype=mimetype,
            as_attachment=True,
            download_name=download_name,
        )

    @app.post("/api/qr-code")
    def create_qr_code():
        if not render_slots.acquire(blocking=False):
            return (
                jsonify({"error": "The QR generator is busy. Please retry shortly."}),
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"Retry-After": "1"},
            )
        try:
            return render_qr_response()
        except QRCodeRequestError as error:
            return jsonify({"error": str(error)}), HTTPStatus.BAD_REQUEST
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
