"""Colour correction for the light strip of the hood.

Green and blue of the strip are far too bright. The factors were matched by eye
on a real hood so that white looks like daylight.
"""

from __future__ import annotations

from .hekr import RGB

GAIN = (1.0, 0.333, 0.216)
GAMMA = 1.5


def to_hood(rgb: RGB, brightness: int) -> RGB:
    """Convert a Home Assistant colour into the values for the hood."""
    top = max(*rgb, 1)
    values = [
        (channel / top) ** GAMMA * gain for channel, gain in zip(rgb, GAIN, strict=True)
    ]
    scale = brightness / max(*values, 0.001)
    red, green, blue = (min(round(value * scale), 255) for value in values)
    return red, green, blue


def from_hood(rgb: RGB) -> tuple[RGB, int]:
    """Convert the values of the hood into a colour and a brightness."""
    values = [channel / gain for channel, gain in zip(rgb, GAIN, strict=True)]
    top = max(*values, 0.001)
    red, green, blue = (round((value / top) ** (1 / GAMMA) * 255) for value in values)
    return (red, green, blue), max(rgb)
