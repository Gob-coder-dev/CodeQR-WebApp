from __future__ import annotations

from dataclasses import dataclass

from qr_code.frame_text import caption_svg
from qr_code.options import QRCodeRequestError, color_to_hex, contrast_ratio, normalize_hex_color


FRAME_QR_SIZE = 300
FRAME_WIDTH = 336
FRAME_QR_LEFT = (FRAME_WIDTH - FRAME_QR_SIZE) // 2
DEFAULT_FRAME_COLOR = "#25241F"
INK_RECT = '<rect x="4" y="4" width="328" height="328" rx="18" fill="none" stroke="{ink}" stroke-width="8"/>'


@dataclass(frozen=True)
class FrameTemplate:
    label: str
    height: int
    qr_top: int
    decoration: str
    caption_box: tuple[int, int, int, int] | None = None
    fixed_color: str | None = None
    caption_color: str | None = None


FRAME_TEMPLATES = {
    "outline": FrameTemplate("Liseré", 336, 18, INK_RECT),
    "corners": FrameTemplate(
        "Quatre coins", 336, 18,
        '<path d="M37 5H17A12 12 0 0 0 5 17V37 M299 5H319A12 12 0 0 1 331 17V37 '
        'M5 299V319A12 12 0 0 0 17 331H37 M331 299V319A12 12 0 0 1 319 331H299" '
        'fill="none" stroke="{ink}" stroke-width="8" stroke-linecap="round"/>',
    ),
    "top": FrameTemplate(
        "Bandeau haut", 382, 64, '<rect width="336" height="382" rx="19" fill="{ink}"/>',
        (22, 16, 292, 34),
    ),
    "bottom": FrameTemplate(
        "Bandeau bas", 382, 18, '<rect width="336" height="382" rx="19" fill="{ink}"/>',
        (22, 332, 292, 34),
    ),
    "bubble": FrameTemplate(
        "Bulle", 400, 82,
        '<rect width="336" height="48" rx="14" fill="{ink}"/>'
        '<path d="M153 46H183L168 60Z" fill="{ink}"/>'
        f'<g transform="translate(0 64)">{INK_RECT}</g>',
        (22, 8, 292, 32),
    ),
    "tag": FrameTemplate(
        "Étiquette", 390, 18,
        '<path d="M16 0H320Q336 0 336 16V340L296 390H40L0 340V16Q0 0 16 0Z" fill="{ink}"/>'
        '<circle cx="18" cy="344" r="3" fill="{text}"/><circle cx="318" cy="344" r="3" fill="{text}"/>',
        (38, 334, 260, 34),
    ),
    "ticket": FrameTemplate(
        "Ticket kraft", 396, 18,
        '<path d="M0 0H336V333A10 10 0 0 0 336 353V396H0V353A10 10 0 0 0 0 333Z" fill="{ink}"/>'
        '<path d="M14 343H322" stroke="#75553B" stroke-width="1.5" stroke-dasharray="4 5"/>'
        '<path d="M8 16V8H328V16M8 379V388H328V379" fill="none" stroke="#75553B" stroke-width="1.5"/>',
        (22, 352, 292, 30), "#DFCCA5", "#3B2A1D",
    ),
}


def frame_sample(template):
    fixed = template.fixed_color
    if fixed:
        decoration = template.decoration.format(ink=fixed, text=template.caption_color)
    else:
        # Use the editor theme, plus a contrasting cutout for solid silhouettes.
        decoration = template.decoration.format(ink="currentColor", text="var(--surface)")
    qr_sample = (
        f'<g transform="translate({FRAME_QR_LEFT} {template.qr_top})">'
        '<rect width="300" height="300" fill="var(--surface)"/>'
        '<path d="M39 39H112V112H39Z M54 54H97V97H54Z M65 65H86V86H65Z '
        'M188 39H261V112H188Z M203 54H246V97H203Z M214 65H235V86H214Z '
        'M39 188H112V261H39Z M54 203H97V246H54Z M65 214H86V235H65Z '
        'M143 50h20v48h-20z M42 140h69v20H42z M146 142h28v26h-28z '
        'M203 131h54v24h-54z M147 192h28v69h-28z M200 200h61v23h-61z M238 238h23v23h-23z" '
        'fill="currentColor" fill-rule="evenodd"/></g>'
    )
    sample_caption = ""
    if template.caption_box:
        x, y, width, height = template.caption_box
        sample_caption = (
            f'<path d="M{x + width * .30} {y + height / 2}h{width * .40}" stroke="'
            f'{template.caption_color or "var(--surface)"}" stroke-width="12" stroke-linecap="round"/>'
        )
    return decoration + qr_sample + sample_caption


@dataclass(frozen=True)
class Frame:
    template: FrameTemplate
    decoration: str
    caption: str

    def geometry(self, qr_size):
        scale = qr_size / FRAME_QR_SIZE
        return (
            round(FRAME_WIDTH * scale), round(self.template.height * scale),
            round(FRAME_QR_LEFT * scale), round(self.template.qr_top * scale),
        )

    def layer(self, qr_size, background, transparent):
        base = "" if transparent else f'<rect width="100%" height="100%" fill="{color_to_hex(background)}"/>'
        return f'{base}<g transform="scale({qr_size / FRAME_QR_SIZE:.9f})">{self.decoration}{self.caption}</g>'


def prepare_frame(style, raw_text, font, raw_color, upload):
    style = str(style or "none").strip().lower()
    if style == "none":
        return None
    template = FRAME_TEMPLATES.get(style)
    if template is None:
        raise QRCodeRequestError("Selected QR frame is not supported.")

    color = normalize_hex_color(template.fixed_color or raw_color, DEFAULT_FRAME_COLOR, "Frame color")
    black, white = (0, 0, 0), (255, 255, 255)
    text_color = template.caption_color or (
        "#FFFFFF" if contrast_ratio(color, white) >= contrast_ratio(color, black) else "#000000"
    )
    caption = caption_svg(raw_text, font, upload, template.caption_box, text_color) if template.caption_box else ""
    return Frame(template, template.decoration.format(ink=color_to_hex(color), text=text_color), caption)
