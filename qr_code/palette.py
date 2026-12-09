"""Contrast validation and nearby QR palette suggestions."""

from itertools import product
from math import dist

from qr_code.options import color_to_hex, contrast_ratio, relative_luminance

RGB = tuple[int, int, int]
MIN_CONTRAST = 3


def has_qr_contrast(colors: tuple[RGB, ...], background: RGB) -> bool:
    if any(contrast_ratio(color, background) < MIN_CONTRAST for color in colors):
        return False
    if len(colors) == 1:
        return True

    start, end = colors
    ramp = (
        tuple((low * (255 - step) + high * step) // 255 for low, high in zip(start, end))
        for step in range(1, 255)
    )
    return all(contrast_ratio(color, background) >= MIN_CONTRAST for color in ramp)


def _oklab(rgb: RGB) -> tuple[float, float, float]:
    # OKLab's axes let us adjust lightness while keeping hue and chroma.
    rgb_unit = [channel / 255 for channel in rgb]
    r, g, b = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb_unit]
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    return (
        .2104542553 * l + .7936177850 * m - .0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + .4505937099 * s,
        .0259040371 * l + .7827717662 * m - .8086757660 * s,
    )


def _linear_rgb(lightness: float, a: float, b: float) -> tuple[float, float, float]:
    l = (lightness + .3963377774 * a + .2158037573 * b) ** 3
    m = (lightness - .1055613458 * a - .0638541728 * b) ** 3
    s = (lightness - .0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * l - 3.3077115913 * m + .2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
        -.0041960863 * l - .7034186147 * m + 1.7076147010 * s,
    )


def _at_lightness(lightness: float, a: float, b: float) -> RGB:
    rgb = _linear_rgb(lightness, a, b)
    if not all(0 <= channel <= 1 for channel in rgb):
        # Reduce chroma only as far as needed to fit the export's sRGB gamut.
        lower, upper = 0.0, 1.0
        for _ in range(12):
            middle = (lower + upper) / 2
            trial = _linear_rgb(lightness, a * middle, b * middle)
            if all(0 <= channel <= 1 for channel in trial):
                lower = middle
            else:
                upper = middle
        rgb = _linear_rgb(lightness, a * lower, b * lower)

    def encode(channel):
        value = 12.92 * channel if channel <= .0031308 else 1.055 * channel ** (1 / 2.4) - .055
        return min(255, max(0, round(value * 255)))

    return tuple(map(encode, rgb))


def suggest_palettes(colors: tuple[RGB, ...], *, fixed_background=False):
    """Return one nearby candidate per intent. The background is the last color."""
    origins = tuple(map(_oklab, colors))
    choices = []
    for index, (color, origin) in enumerate(zip(colors, origins)):
        candidates = {color}
        if not (fixed_background and index == len(colors) - 1):
            candidates.update(_at_lightness(step / 32, origin[1], origin[2]) for step in range(33))
        choices.append(sorted(candidates))

    gradient = len(colors) == 3
    gradient_span = dist(*origins[:2]) if gradient else 0
    labs = {color: _oklab(color) for group in choices for color in group}
    light = {color: relative_luminance(color) + .05 for color in labs}
    distances = [
        {color: dist(origin, labs[color]) for color in group} for origin, group in zip(origins, choices)
    ]
    keys = ("foreground", "secondary", "background") if gradient else ("foreground", "background")
    remaining = {"balanced", *(keys[:-1] if fixed_background else keys)}
    ranked = []
    for candidate in product(*choices):
        background = light[candidate[-1]]
        foreground = [light[color] for color in candidate[:-1]]
        if not (all(value * MIN_CONTRAST <= background for value in foreground)
                or all(background * MIN_CONTRAST <= value for value in foreground)):
            continue
        changes = [distance[color] for distance, color in zip(distances, candidate)]
        loss = max(0, gradient_span * .7 - dist(labs[candidate[0]], labs[candidate[1]])) if gradient else 0
        ranked.append((max(changes) + loss, sum(changes), candidate))

    suggestions = {}
    for _, _, candidate in sorted(ranked):
        intents = {key for key, original, chosen in zip(keys, colors, candidate) if original == chosen}
        pinned = set(keys[:-1] if fixed_background else keys) & intents
        if not pinned:
            intents.add("balanced")
        matches = remaining & intents
        if not matches or not has_qr_contrast(candidate[:-1], candidate[-1]):
            continue
        for key in matches:
            suggestions[key] = [color_to_hex(color) for color in candidate]
        remaining -= matches
        if not remaining:
            break
    return suggestions
