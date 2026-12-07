from __future__ import annotations

from dataclasses import dataclass
from math import cos, sin, tau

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
    width: int = FRAME_WIDTH
    qr_left: int = FRAME_QR_LEFT
    caption_font_size: int = 29


def balloon_crown(colors):
    balloons = ((29, 47, 21, 28), (78, 35, 23, 30), (133, 52, 22, 29),
                (190, 33, 23, 27), (244, 51, 24, 30), (302, 41, 22, 29))
    shapes = ['<g fill="none" stroke="{ink}" stroke-width="2" opacity=".8">']
    for (x, y, _, ry) in balloons:
        start = y + ry + 2
        shapes.append(f'<path d="M{x} {start}q-11 11 2 17t-1 16"/>')
    shapes.append("</g>")
    for (x, y, rx, ry), color in zip(balloons, colors, strict=True):
        foot = y + ry
        shapes.append(f'<path d="M{x} {foot - 2}l-4 7h8z" fill="{color}"/>')
        shapes.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{color}"/>')
        shapes.append(f'<path d="M{x-rx+7} {y-5}q0-9 7-14" fill="none" stroke="white" '
                      'stroke-width="3" stroke-linecap="round" opacity=".58"/>')
    return "".join(shapes)


BALLOON_BASE = (
    '<rect x="4" y="106" width="328" height="364" rx="18" fill="{ink}"/>'
    '<path d="M4 13l4 4m105-9l-3 6m102 0l4-5m111 69l4 5M67 83l5 4m133-4l-3 6m75-11l4 4" '
    'stroke="{ink}" stroke-width="3" stroke-linecap="round" opacity=".55"/>'
)


def star_border():
    stars = (
        (29, 42, 24), (109, 29, 20), (211, 31, 29), (312, 28, 19), (392, 43, 26),
        (24, 126, 18), (396, 126, 19), (22, 220, 20), (398, 220, 20),
        (24, 312, 18), (396, 312, 18),
        (28, 406, 25), (115, 416, 19), (210, 416, 26), (306, 415, 20), (391, 406, 25),
    )
    polygons = []
    for x, y, radius in stars:
        points = []
        for index in range(10):
            angle = index * tau / 10 - tau / 4
            distance = radius * (0.46 if index % 2 else 1)
            points.append(f"{x + distance * cos(angle):.2f},{y + distance * sin(angle):.2f}")
        polygons.append(f'<polygon points="{" ".join(points)}"/>')
    return '<g fill="{ink}">' + "".join(polygons) + "</g>"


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
        "Bulle en haut", 400, 82,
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
    "double_border": FrameTemplate(
        "Double liseré", 336, 18,
        '<g fill="none" stroke="{ink}"><rect x="3" y="3" width="330" height="330" rx="14" stroke-width="5"/>'
        '<rect x="11" y="11" width="314" height="314" rx="8" stroke-width="2"/></g>',
    ),
    "dashed": FrameTemplate(
        "Pointillés", 336, 18,
        '<rect x="5" y="5" width="326" height="326" rx="14" fill="none" stroke="{ink}" '
        'stroke-width="6" stroke-dasharray="14 8" stroke-linecap="round"/>',
    ),
    "stamp": FrameTemplate(
        "Timbre", 336, 18,
        '<rect x="7" y="7" width="322" height="322" rx="5" fill="none" stroke="{ink}" stroke-width="9"/>'
        '<rect x="6" y="6" width="324" height="324" rx="7" fill="none" stroke="{paper}" '
        'stroke-width="5" stroke-dasharray="1 9" stroke-linecap="round"/>',
    ),
    "photo": FrameTemplate(
        "Photo instantanée", 400, 18,
        '<rect x="3" y="3" width="330" height="394" rx="11" fill="#FFF9EE" stroke="{ink}" stroke-width="6"/>'
        '<path d="M20 326H316M125 382H211" stroke="{ink}" stroke-width="2" opacity=".48"/>',
        (22, 339, 292, 33), caption_color="#25241F",
    ),
    "sectioned": FrameTemplate(
        "Encart à bordure", 382, 18,
        '<rect x="4" y="4" width="328" height="374" rx="10" fill="#FFFFFF" stroke="{ink}" stroke-width="8"/>'
        '<path d="M4 323H332" fill="none" stroke="{ink}" stroke-width="5"/>',
        (23, 332, 290, 36), caption_color="#25241F",
    ),
    "bubble_bottom": FrameTemplate(
        "Bulle en bas", 400, 18,
        INK_RECT + '<rect y="352" width="336" height="48" rx="14" fill="{ink}"/>'
        '<path d="M153 354H183L168 340Z" fill="{ink}"/>',
        (22, 360, 292, 32),
    ),
    "speech_card": FrameTemplate(
        "Carte dialogue", 390, 18,
        '<rect width="336" height="390" rx="22" fill="{ink}"/>'
        '<path d="M18 315H61L18 348Z" fill="{paper}"/>',
        (32, 343, 272, 32),
    ),
    "ribbon": FrameTemplate(
        "Ruban", 410, 18,
        '<rect x="35" y="4" width="330" height="330" rx="4" fill="none" stroke="{ink}" stroke-width="7"/>'
        '<path d="M3 316H35L51 331V379H3L19 347Z M397 316H365L349 331V379H397L381 347Z" fill="{ink}"/>'
        '<path d="M30 331L35 316L51 331Z M370 331L365 316L349 331Z" '
        'fill="{text}" opacity=".28"/>'
        '<rect x="30" y="331" width="340" height="73" rx="4" fill="{ink}"/>',
        (50, 343, 300, 49), width=400, qr_left=50, caption_font_size=35,
    ),
    "side_label": FrameTemplate(
        "Étiquette latérale", 336, 18,
        INK_RECT + '<path d="M332 111H528Q543 111 543 126V210Q543 225 528 225H332Z" fill="{ink}"/>',
        (350, 130, 176, 76), width=546, caption_font_size=36,
    ),
    "clapper": FrameTemplate(
        "Clap de cinéma", 428, 85,
        '<rect x="0" y="69" width="336" height="359" rx="16" fill="{ink}"/>'
        '<path d="M9 67H327V77H9Z" fill="{text}" opacity=".72"/>'
        '<g transform="rotate(-7 0 42)"><rect x="4" y="42" width="324" height="24" rx="4" fill="{ink}"/>'
        '<path d="M25 42h24l-14 24H11z M85 42h24l-14 24H71z M145 42h24l-14 24h-24z '
        'M205 42h24l-14 24h-24z M265 42h24l-14 24h-24z" fill="{text}"/></g>'
        '<circle cx="17" cy="69" r="4" fill="{text}"/>',
        (24, 390, 288, 30),
    ),
    "phone": FrameTemplate(
        "Téléphone", 414, 46,
        '<rect width="336" height="414" rx="34" fill="{ink}"/>'
        '<rect x="140" y="18" width="56" height="6" rx="3" fill="{text}"/>'
        '<circle cx="212" cy="21" r="4" fill="{text}"/>'
        '<rect x="131" y="397" width="74" height="4" rx="2" fill="{text}" opacity=".7"/>',
        (22, 354, 292, 33),
    ),
    "party": FrameTemplate(
        "Ballons multicolores", 474, 120,
        BALLOON_BASE + balloon_crown(("#F06E78", "#F8B84E", "#73B7D6", "#9B86DB", "#63BFAB", "#EE8E66")),
        (25, 431, 286, 30), "#344968", "#FFFFFF",
    ),
    "balloons": FrameTemplate(
        "Ballons unis", 474, 120,
        BALLOON_BASE + balloon_crown(("{ink}",) * 6),
        (25, 431, 286, 30),
    ),
    "cup": FrameTemplate(
        "Tasse", 495, 110,
        '<path d="M339 164H364C408 164 435 188 435 226C435 269 401 298 359 298H339Z '
        'M347 183H364C398 183 417 201 417 227C417 258 394 279 359 279H347Z" '
        'fill="{ink}" fill-rule="evenodd"/>'
        '<path d="M111 67c-17-11-17-19-3-31s15-20 4-28 '
        'M182 67c-17-11-17-19-3-31s15-20 4-28 M253 67c-17-11-17-19-3-31s15-20 4-28" '
        'fill="none" stroke="{ink}" stroke-width="9" stroke-linecap="round"/>'
        '<path d="M26 96H338Q349 96 349 107V386Q349 424 310 424H54Q15 424 15 386V107Q15 96 26 96Z" '
        'fill="{paper}" stroke="{ink}" stroke-width="9"/>'
        '<path d="M3 445Q3 441 8 441H356Q361 441 361 445Q347 489 294 489H70Q17 489 3 445Z" fill="{ink}"/>',
        (43, 448, 278, 33), width=440, qr_left=32,
    ),
    "envelope": FrameTemplate(
        "Enveloppe", 453, 18,
        '<g stroke="{ink}" stroke-width="8" stroke-linejoin="round">'
        '<path d="M9 295L200 139L391 295V424H9Z" fill="{ink}"/>'
        '<path d="M35 345V17Q35 5 47 5H353Q365 5 365 17V345L200 401Z" fill="{paper}"/>'
        '<path d="M9 295L184 415Q200 427 216 415L391 295V429Q391 445 375 445H25Q9 445 9 429Z" fill="{paper}"/>'
        '<path d="M12 435L183 359Q200 351 217 359L388 435Q384 445 372 445H28Q16 445 12 435Z" fill="#FFFFFF"/></g>',
        (56, 389, 288, 38), caption_color="#25241F", width=400, qr_left=50, caption_font_size=32,
    ),
    "hand": FrameTemplate(
        "Sur un plateau", 531, 72,
        '<rect x="55" y="2" width="280" height="40" rx="10" fill="{ink}"/>'
        f'<g transform="translate(27 54)">{INK_RECT}</g>'
        '<path d="M55 486L114 463Q137 454 155 460L204 473L260 446'
        'Q280 434 292 441Q307 450 293 462L235 504Q218 515 193 512L120 501'
        'Q99 498 72 513Z" fill="{paper}" stroke="{ink}" stroke-width="7" stroke-linejoin="round"/>'
        '<path d="M144 483L200 490Q220 492 225 483Q230 474 204 473" '
        'fill="none" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>'
        '<path d="M14 412H376L361 427Q347 441 322 441H68Q43 441 29 427Z" fill="{ink}"/>'
        '<path d="M7 412H383" stroke="{ink}" stroke-width="10" stroke-linecap="round"/>'
        '<path d="M7 489L53 474L73 515L29 529Z" fill="{ink}"/>',
        (68, 6, 254, 32), width=390, qr_left=45,
    ),
    "sparkles": FrameTemplate(
        "Étoiles", 448, 74,
        '<rect x="47" y="61" width="326" height="326" rx="16" fill="none" stroke="{ink}" stroke-width="5"/>'
        + star_border(), width=420, qr_left=60,
    ),
    "film": FrameTemplate(
        "Pellicule", 336, 18,
        '<rect width="336" height="336" rx="8" fill="{ink}"/>'
        '<path d="M8 16V320M328 16V320" fill="none" stroke="{text}" stroke-width="8" stroke-dasharray="17 15"/>',
    ),
    "gift": FrameTemplate(
        "Cadeau", 431, 76,
        '<rect y="64" width="336" height="365" rx="14" fill="{ink}"/>'
        '<path d="M168 63C125 54 93 47 93 25C93 7 110 3 127 12C144 21 161 39 168 63Z '
        'M168 63C211 54 243 47 243 25C243 7 226 3 209 12C192 21 175 39 168 63Z" '
        'fill="none" stroke="{ink}" stroke-width="8" stroke-linejoin="round"/>'
        '<circle cx="168" cy="61" r="13" fill="{ink}"/>',
        (24, 385, 288, 33),
    ),
    "lanyard": FrameTemplate(
        "Badge suspendu", 421, 76,
        '<path d="M15 57L49 10H287L321 57V405Q321 419 307 419H29Q15 419 15 405Z '
        'M133 29Q128 29 128 35Q128 41 133 41H203Q208 41 208 35Q208 29 203 29Z" '
        'fill-rule="evenodd" fill="{ink}"/>'
        '<path d="M51 386H285" stroke="{text}" stroke-width="2" opacity=".55"/>',
        (25, 389, 286, 27),
    ),
}


def frame_sample(template):
    fixed = template.fixed_color
    if fixed:
        decoration = template.decoration.format(ink=fixed, text=template.caption_color or "#FFFFFF", paper="var(--surface)")
    else:
        # Use the editor theme, plus a contrasting cutout for solid silhouettes.
        decoration = template.decoration.format(ink="currentColor", text="var(--surface)", paper="var(--surface)")
    qr_sample = (
        f'<g transform="translate({template.qr_left} {template.qr_top})">'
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
    ink: str
    text_color: str
    caption: str

    def geometry(self, qr_size):
        scale = qr_size / FRAME_QR_SIZE
        return (
            round(self.template.width * scale), round(self.template.height * scale),
            round(self.template.qr_left * scale), round(self.template.qr_top * scale),
        )

    def layer(self, qr_size, background, transparent):
        base = "" if transparent else f'<rect width="100%" height="100%" fill="{color_to_hex(background)}"/>'
        decoration = self.template.decoration.format(ink=self.ink, text=self.text_color, paper=color_to_hex(background))
        return f'{base}<g transform="scale({qr_size / FRAME_QR_SIZE:.9f})">{decoration}{self.caption}</g>'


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
    caption = (
        caption_svg(raw_text, font, upload, template.caption_box, text_color, font_size=template.caption_font_size)
        if template.caption_box else ""
    )
    return Frame(template, color_to_hex(color), text_color, caption)
