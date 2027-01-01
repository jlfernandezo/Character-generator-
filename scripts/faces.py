"""Continuous head deformations shared by skin, facial features, hair and headwear."""
from typing import NamedTuple
import numpy as np


class Profile(NamedTuple):
    # Regional width adjustments, then offsets in design cm and feature scales.
    temple: float
    cheek: float
    jaw: float
    chin: float
    fullness: float
    eye_shift: float
    eye_tilt: float
    brow_lift: float
    nose_width: float
    lip_width: float
    lip_height: float


PROFILES = {
    'oval':    Profile(0,     0,     0,     0,     0,    0,    0,    0,    1,    1,    1),
    'round':   Profile(.026,  .052,  .006, -.04,   .39,  .12, -.04,  .11,  1.08, .96,  1.15),
    'square':  Profile(.016,  .005,  .095,  .115, -.09, -.12, -.08, -.28,  1.12, 1.11, .85),
    'heart':   Profile(.048,  .012, -.052, -.085,  .17,  .15,  .10,  .23,  .91,  1.06, 1.17),
    'diamond': Profile(-.037, .025, -.018, -.061,  .04,  .06,  .14,  .08,  1.04, 1.08, .93),
    'long':    Profile(-.03, -.036, -.028,  .014, -.21, -.08, -.03, -.09,  .92,  .91,  .90),
}


def sculpt(points, recipe):
    """Use one smooth field for all layers. Z extrema and eye sockets stay aligned."""
    p = PROFILES[recipe.get('face_shape', 'oval')]
    female = recipe['sex'] == 'female'
    q = points.copy()
    x, y, z = points.T
    u = np.abs(x+1)
    side = np.clip((u-3.25)/3, 0, 1)
    side = side*side*(3-2*side)
    front = np.clip((y-5)/4, 0, 1)
    def band(center, spread):
        return np.exp(-((z-center)/spread)**2)

    # Broaden the lower cheek and soften the jaw without stretching the eyes.
    width = (p.temple*band(169.7, 4.3) + p.cheek*band(164.1, 3.15)
             + p.jaw*band(159.6, 2.8) + p.chin*band(156.4, 1.9))
    if female:
        width += .056*band(162.2, 3.55) + .041*band(158.6, 2.85)
    width += (recipe.get('cheeks', 1.)-1)*band(162.6, 3.3)
    q[:, 0] += (x+1)*width*side
    volume = p.fullness + (.32 if female else 0) + 3*(recipe.get('cheeks', 1.)-1)
    # Round MakeHuman heads already have malar volume. Spread the added
    # fullness down the cheek and avoid stretching the eyelids twice.
    round_mh = recipe.get('face_shape') == 'round' and recipe.get('makehuman')
    pad = .74*band(162.25, 3.) if round_mh else band(162.8, 2.5)
    q[:, 1] += volume*pad*np.exp(-((u-4.5)/1.95)**2)*front

    # Shift the eyelids, irises and brows together, fading into the temples.
    eye = np.exp(-((u-3.1)/2.45)**4)*front
    shift = p.eye_shift + 3.1*(recipe.get('eye_spacing', 1.)-1)
    q[:, 0] += np.sign(x+1)*shift*eye*band(167.5, 2.3)
    q[:, 2] += eye*(p.eye_tilt*(u-3.1)*band(167, 1.03) + p.brow_lift*band(168.95, .83))
    nasal = np.exp(-(u/2.05)**4)*band(163.6, 1.45)*front
    lips = np.exp(-(u/3.15)**4)*band(160.3, 1.32)*front
    q[:, 0] += (x+1)*((p.nose_width-1)*nasal + (p.lip_width*recipe.get('mouth', 1.)-1)*lips)
    q[:, 2] += (z-160.3)*(p.lip_height-1)*lips
    if recipe.get('face_shape') == 'round':
        if round_mh:
            q[:, 0] += (x+1)*side*.022*(band(161.8, 3.25)-band(164.1, 3.15))
        q[:, 0] -= (x+1)*.036*side*band(158.4, 1.6)
        stretch = .045 if round_mh else .19
        q[:, 2] += stretch*eye*band(167, 1.05)*(z-167) + .22*lips
    if recipe.get('finish') == 'natural':
        # The mask follows the skin, oral cavity, facial landmarks and beard together.
        # Both the eye line and chin tip stay fixed when lengthening the midface.
        depth = np.clip((y-1.)/5., 0, 1)
        below = np.clip((166.-z)/5.7, 0, 1)
        fade = np.clip((z-155.4)/3.9, 0, 1)
        q[:, 2] -= 6.7*(recipe.get('midface_length',1.)-1)*below*fade*depth
        fullness = (recipe.get('lower_cheek',1.)-1)*band(160.7,3.25)
        q[:, 1] += 4.*fullness*front*np.exp(-((u-4.6)/1.8)**2)
        if recipe.get('face_shape', 'oval') == 'oval':
            # In an oval the cheek pad projects forward. Its lateral influence
            # must fall off before the jaw angle, even when the pad is full.
            downward = np.clip((163.6-z)/5.1, 0., 1.)
            taper = downward**2*(3.-2.*downward)
            fullness *= 1.-.57*taper
            # The basic female mesh already narrows toward the chin.
            narrowing = 0. if female else .032
            broad = max(0., recipe.get('jaw', 1.)-1.)
            # Protect the central mouth and nose. Keep one continuous field
            # across skin, beard cards and smile targets.
            lateral = np.clip((u-2.7)/2.45, 0., 1.)
            lateral = lateral**2*(3.-2.*lateral)
            q[:, 0] -= (x+1)*lateral*taper*(narrowing+.29*broad)
        q[:, 0] += (x+1)*fullness*side
    return q
