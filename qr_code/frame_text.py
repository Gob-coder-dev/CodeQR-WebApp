from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import BinaryIO
from unicodedata import normalize

import uharfbuzz as hb

from qr_code.options import QRCodeRequestError


FRAME_FONTS = {
    "sans": "DM Sans",
    "serif": "DM Serif Text",
    "mono": "IBM Plex Mono",
    "display": "Archivo Black",
}
MAX_FRAME_TEXT = 64
MAX_FRAME_FONT_BYTES = 768 * 1024
MAX_CAPTION_PATH_COMMANDS = 25_000
INVALID_FONT = "Frame font must be a valid TTF or OTF file."
MISSING_GLYPH = "The selected font cannot draw some characters in the frame text."
FONT_PATH = Path(__file__).with_name("fonts")


class GlyphPath:
    def __init__(self):
        self.commands = []
        self.x = self.y = 0

    def append(self, command, *points):
        if len(self.commands) <= MAX_CAPTION_PATH_COMMANDS:
            coords = " ".join(f"{x + self.x:.2f} {y + self.y:.2f}" for x, y in points)
            self.commands.append(command + coords)

    def moveTo(self, point):
        self.append("M", point)

    def lineTo(self, point):
        self.append("L", point)

    def qCurveTo(self, *points):
        self.append("Q", *points)

    def curveTo(self, *points):
        self.append("C", *points)

    def closePath(self):
        self.append("Z")


@lru_cache(maxsize=len(FRAME_FONTS))
def preset_font(style):
    return (FONT_PATH / (FRAME_FONTS[style].replace(" ", "-") + ".ttf")).read_bytes()


def load_frame_font(style: str, upload: BinaryIO | None):
    if style == "custom":
        if upload is None:
            raise QRCodeRequestError("Choose a TTF or OTF font for the frame.")
        data = upload.read(MAX_FRAME_FONT_BYTES + 1)
        if len(data) > MAX_FRAME_FONT_BYTES:
            raise QRCodeRequestError("Frame font must be 768 KiB or smaller.")
    elif style in FRAME_FONTS:
        data = preset_font(style)
    else:
        raise QRCodeRequestError("Selected frame font is not supported.")

    if data[:4] not in {b"\x00\x01\x00\x00", b"OTTO"}:
        raise QRCodeRequestError(INVALID_FONT)
    face = hb.Face(data)
    outline_tables = {"glyf", "CFF ", "CFF2"}
    if not face.glyph_count or face.upem <= 0 or not outline_tables.intersection(face.table_tags):
        raise QRCodeRequestError(INVALID_FONT)
    return hb.Font(face)


def caption_svg(raw_text, font_style, upload, box, fill):
    caption = normalize("NFC", " ".join(str(raw_text or "").split()))
    if not caption:
        return ""
    if len(caption) > MAX_FRAME_TEXT:
        raise QRCodeRequestError("Frame text must be 64 characters or fewer.")
    try:
        caption.encode("utf-8")
    except UnicodeEncodeError as error:
        raise QRCodeRequestError("QR fields must be valid Unicode text.") from error

    font = load_frame_font(str(font_style or "sans").strip().lower(), upload)
    buffer = hb.Buffer()
    buffer.add_str(caption)
    buffer.guess_segment_properties()
    hb.shape(font, buffer)
    glyphs = GlyphPath()
    left = bottom = float("inf")
    right = top = float("-inf")
    cursor_x = cursor_y = 0
    for info, location in zip(buffer.glyph_infos, buffer.glyph_positions):
        if info.codepoint == 0:
            raise QRCodeRequestError(MISSING_GLYPH)
        glyphs.x = cursor_x + location.x_offset
        glyphs.y = cursor_y + location.y_offset
        cursor_x += location.x_advance
        cursor_y += location.y_advance
        extent = font.get_glyph_extents(info.codepoint)
        if extent is None or not extent.width or not extent.height:
            continue
        left = min(left, glyphs.x + extent.x_bearing)
        right = max(right, glyphs.x + extent.x_bearing + extent.width)
        top = max(top, glyphs.y + extent.y_bearing)
        bottom = min(bottom, glyphs.y + extent.y_bearing + extent.height)
        font.draw_glyph_with_pen(info.codepoint, glyphs)
        if len(glyphs.commands) > MAX_CAPTION_PATH_COMMANDS:
            raise QRCodeRequestError("The selected font is too complex for the frame text.")

    if not glyphs.commands or right <= left or top <= bottom:
        raise QRCodeRequestError(MISSING_GLYPH)
    x, y, width, height = box
    scale = min(29 / font.face.upem, width / (right - left), height / (top - bottom))
    origin_x = x + (width - scale * (left + right)) / 2
    origin_y = y + (height + scale * (top + bottom)) / 2
    path = "".join(glyphs.commands)
    return (
        f'<path d="{path}" fill="{fill}" '
        f'transform="translate({origin_x:.4f} {origin_y:.4f}) scale({scale:.8f} {-scale:.8f})"/>'
    )
