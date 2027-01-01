"""Compare rest geometry before Blender reduction. Use the same script on both revisions."""
import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np

PRESETS = ("ana", "mateo", "tomas", "ines", "dario", "clara", "vera")


def measure(recipe, cap):
    import geometry
    parts = {}
    for section, key, vertices, _ in geometry.surfaces(recipe, cap):
        if section != "01 Rostro":
            break
        parts[key] = vertices
    eyes = parts["Avellana"].reshape(2, 5, 19, 3)
    centres = eyes.mean(axis=(1, 2))
    span = np.linalg.norm(centres[1]-centres[0])
    skin = parts["Piel"]-centres.mean(axis=0)
    middle = skin[(abs(skin[:, 0]) < .10) & (skin[:, 1] > -2)]
    # Front meridian of the parametric head, in design cm after morphs.
    middle = middle[middle[:, 2].argsort()]
    root = np.interp(0., middle[:, 2], middle[:, 1])
    nose = middle[(middle[:, 2] < -1) & (middle[:, 2] > -5)]
    tip = nose[nose[:, 1].argmax()]
    lips = np.stack([parts[k].reshape(5, 19, 3) for k in ("Labio", "Bermellón")])
    gap = np.max(np.linalg.norm(lips[0,0]-lips[1,0], axis=1))
    if gap > 1.e-6 or not np.all(np.diff(eyes[..., 2], axis=1) > 0):
        raise ValueError("Invalid closure or inverted eyelid")
    return np.round([(tip[1]-root)/span, -tip[2]/span,
                     np.ptp(lips[0,0,:,0])/span,
                     np.mean(eyes[:,-1,9,2]-eyes[:,0,9,2])/span], 5).tolist()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--levels", nargs="+", type=int, default=[14000, 8000])
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve() / "scripts"))
    import create
    import mh_finish
    os.environ["SMS2_CLOSE_PREVIEW"] = "1"
    depth = mh_finish.tile("depth")[:, 150] * .025
    ref = (depth[211:266].max()-depth[184])/6.4
    print(json.dumps(dict(cc0_tip_projection=round(float(ref), 5),
                          columns=["projection", "tip_drop", "mouth_width", "aperture"])))
    for name in PRESETS:
        r = {**create.DEFAULT, **create.PRESETS[name], "makehuman": True,
             "detail": "low", "smile": .5 if name == "vera" else 0.}
        for cap in args.levels:
            print(json.dumps([name, r["seed"], cap, measure(r, cap)]), flush=True)
