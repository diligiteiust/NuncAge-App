"""Tells hair from skin and clothes by its color, for the other tools here."""
import colorsys

import numpy as np


def wanted(color):
    """Hue, strength, and brightness of a color such as b45537."""
    return colorsys.rgb_to_hsv(*(int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)))


def is_hair(rgb, like):
    """`rgb` from 0 to 1. `like` comes from `wanted`."""
    hue, strength, light = colorsys.rgb_to_hsv(*rgb)
    if like[2] < 0.25:  # Black hair has no reliable hue.
        return light < 0.35
    if like[1] < 0.12:  # Neither has silver hair, but skin is always stronger.
        return strength < 0.12 and light > like[2] * 0.55
    apart = min(abs(hue - like[0]), 1 - abs(hue - like[0]))
    return apart < 0.04 and strength > like[1] * 0.7 and like[2] * 0.4 < light < like[2] * 1.25


KINDS = {
    "brown": lambda r, g, b, m: (m < 0.6) & (r - b > 0.035) & (r - b < 0.32) & ((m < 0.47) | (r - b < 0.2)),
    "red": lambda r, g, b, m: (r > g * 1.5) & (b < r * 0.62) & (m < 0.9),  # Not a short, light beard: it looks like skin.
    "orange": lambda r, g, b, m: (r > g * 1.35) & (b < r * 0.42),
    "black": lambda r, g, b, m: (m < 0.3) & (r - b < 0.07),
    "navy": lambda r, g, b, m: (b > r * 1.12) & (m < 0.52),
    "silver": lambda r, g, b, m: (m > 0.36) & (r - b < 0.05) & (b - r < 0.2) & (np.abs(g - r) < 0.12),
    "fur": lambda r, g, b, m: (np.maximum(r, np.maximum(g, b)) - np.minimum(r, np.minimum(g, b)) < 0.16) & (m > 0.13) & (m < 0.62),
}


def looks(kind, colors):
    """Which of many colors (last axis: red, green, blue from 0 to 1) belong to this kind of hair."""
    r, g, b = (colors[..., i] for i in range(3))
    return KINDS[kind](r, g, b, colors[..., :3].max(-1))
