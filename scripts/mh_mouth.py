"""Rest lips shared by the MakeHuman generator, landmark fit and NPC bake."""

import numpy as np

COLUMNS = 19
ROWS = (0.0, 0.16, 0.44, 0.76, 1.0)
HALF_WIDTH = 2.64
NOSE_BASE = -4.43


def seam(t):
    """Mouth closure in cm, before expression and face controls."""
    u = abs(t)
    return (
        -6.60
        + 0.105 * t * t
        - 0.046 * np.exp(-((t / 0.18) ** 2))
        + 0.052 * np.exp(-(((u - 0.27) / 0.19) ** 2))
        - 0.046 * np.exp(-(((u - 0.65) / 0.24) ** 2))
        + 0.013 * t
    )


def parameters():
    return np.meshgrid(np.linspace(-1.0, 1.0, COLUMNS), np.array(ROWS))


def surface(front, upper):
    """Roll each lip away from the common seam and back into the facial plane."""
    t, f = parameters()
    u = abs(t)
    x = t * HALF_WIDTH
    taper = np.maximum(0.018, 1 - t * t)
    if upper:
        height = (0.575 + 0.147 * np.exp(-(((u - 0.26) / 0.16) ** 2))) * taper**0.83
        arc = 0.198
    else:
        height = -0.80 * taper**1.18
        arc = 0.229
    z = seam(t) + f * height
    offset = (0.113 * (1 - f) + arc * np.sin(np.pi * f) * (1 + (0.37 if upper else -0.23)*(0.5-f))) * taper**0.75
    y = front(x, z) + offset + 0.024 - 0.042 * f**5
    return np.stack((x, y, z), axis=-1)


def pigment(t, f, skin, upper):
    """Tint from the recipe, with a soft edge and a narrow contact shadow."""
    outer = np.clip((f - 0.65) / 0.35, 0, 1)
    fade = 1 - 0.78 * outer**2 * (3 - 2 * outer)
    tint = np.array([0.86, 0.61, 0.67] if upper else [0.94, 0.68, 0.73])
    color = skin * (1 + (tint - 1) * fade[:, None])
    contact = 0.46 * np.exp(-((f / 0.105) ** 2))
    corners = 0.12 * abs(t) ** 4 * (1 - f)
    grain = (
        0.014 * np.sin(129 * t + 1.8 * f) * np.sin(57 * t - 2 * f) * np.sin(np.pi * f)
    )
    return np.clip(color * (1 - contact - corners + grain)[:, None], 0, 1)


def compact_uv(size, strip, upper):
    """Fit two continuous lip grids beside the eyes on small NPC atlases."""
    # The eye tiles fill the first four strip heights. Leave four pixels
    # around each grid, including on the side next to the eye texture.
    t, f = parameters()
    width = (size - 4 * strip) // 2
    left = 4 * strip + (0 if upper else width)
    u = left + 4 + (width - 8) * (1 + t) / 2
    v = size - strip + 4 + (strip - 8) * f
    return np.column_stack((u.ravel(), v.ravel())) / size
