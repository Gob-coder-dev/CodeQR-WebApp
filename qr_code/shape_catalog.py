from qr_code.module_patterns import MODULE_PATTERNS
from qr_code.shapes import DECORATIVE_SHAPES


MODULE_LABELS = {
    "square": "Classique",
    "rounded": "Arrondi",
    "gapped": "Espacé",
    "circle": "Points",
    "horizontal": "Barres horizontales",
    "vertical": "Barres verticales",
    "angular": "Biseautés liés",
    "swirl": "Volutes",
    **{style: label for style, (label, _) in DECORATIVE_SHAPES.items()},
    **MODULE_PATTERNS,
}

MODULE_ORDER = (
    "square", "rounded", "gapped", "circle",
    "horizontal", "vertical",
    "diamond", "hexagon", "octagon", "beveled", "tilted_squares",
    "star", "sparkle", "heart", "drop", "petal", "cross", "soft_plus", "diagonal_cross",
    "blob", "rounded_clusters", "angular", "faceted", "ribbon", "swirl", "ellipse",
)

MODULE_CHOICES = tuple((style, f"module.{style}", MODULE_LABELS[style]) for style in MODULE_ORDER)

OUTLINE_CHOICES = (
    ("match", "module.match", "Identique aux modules si compatible"),
    ("square", "module.square", "Classique"),
    ("rounded", "module.rounded", "Arrondi"),
    ("circle", "shapes.circularEyes", "Ronds"),
    ("angular", "shapes.angularEyes", "Contour biseauté"),
    ("slanted", "shapes.slanted", "Contour incliné"),
    ("round_window", "shapes.windowEyes", "Fenêtre arrondie"),
    ("sculpted", "shapes.sculptedEyes", "Contour sculpté"),
    ("concave", "shapes.concave", "Coins creusés"),
    ("scalloped", "shapes.stampEyes", "Timbre"),
    ("beaded", "shapes.beaded", "Contour perlé"),
    ("soft_ne", "shapes.softNE", "Arrondi haut droit"),
    ("soft_se", "shapes.softSE", "Arrondi bas droit"),
    ("soft_sw", "shapes.softSW", "Arrondi bas gauche"),
    ("soft_nw", "shapes.softNW", "Arrondi haut gauche"),
    ("soft_top", "shapes.softTop", "Arrondi en haut"),
    ("soft_right", "shapes.softRight", "Arrondi à droite"),
    ("soft_bottom", "shapes.softBottom", "Arrondi en bas"),
    ("soft_left", "shapes.softLeft", "Arrondi à gauche"),
    ("soft_slash", "shapes.softSlash", "Diagonale montante"),
    ("soft_backslash", "shapes.softBackslash", "Diagonale descendante"),
)

CENTER_CHOICES = (
    ("auto", "shapes.autoCenter", "Selon le contour"),
    ("square", "module.square", "Classique"),
    ("soft_square", "module.rounded", "Arrondi"),
    ("circle", "shapes.circularEyes", "Ronds"),
    ("rounded_corner", "shapes.roundedCorner", "Coin arrondi"),
    ("leaf", "shapes.leaf", "Feuille"),
    ("slanted", "shapes.slantedCenter", "Carré incliné"),
    ("beaded", "shapes.beadedCenter", "Carré perlé"),
    ("concave", "shapes.concave", "Coins creusés"),
    *((style, f"module.{style}", MODULE_LABELS[style]) for style in ("diamond", "hexagon", "octagon", "beveled")),
    ("bars_horizontal", "shapes.barsHorizontal", "Trois barres horizontales"),
    ("bars", "shapes.barsVertical", "Trois barres verticales"),
    ("dot_grid", "shapes.dotGrid", "Neuf points"),
    ("star", "module.star", "Étoile"),
    ("pinwheel", "shapes.pinwheel", "Étoile incurvée"),
    ("flower", "shapes.flower", "Fleur"),
    *((style, f"module.{style}", MODULE_LABELS[style]) for style in ("heart", "drop", "cross")),
    ("saltire", "shapes.saltire", "Croix diagonale"),
)
