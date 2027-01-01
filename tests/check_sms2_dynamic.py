"""Check detachable phone contact directly on generated SMS2 GLBs, without motion capture."""

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from phone_contact import planes
from phone_fit import fit_dynamic
from sms2_phone import Contact


def check(path):
    c = Contact(path)
    c.blend_joints(finish=False)
    c.blend_joints(finish=True)
    gesture = fit_dynamic(c)
    support = np.isin(c.owner, c.indices[:12])[c.faces].any(axis=1)
    pad = c.owner == c.indices[-1]
    positions = []
    margins = []
    # Sample the full cycle and the midpoints of the fitted keyframes.
    for phase in np.linspace(0, 1, 289):
        p = c.skin(gesture(phase))
        gap = planes(p[c.faces], c.half)[1].max(axis=1) * 1000
        assert gap.min() > 0, (path, phase, gap.min())
        assert gap[support].min() < 1.5, (path, phase, gap[support].min())
        margins.append(gap.min())
        glass = pad & (np.abs(p[:, 0]) < c.half[0] - .002) & (np.abs(p[:, 2]) < c.half[2] - .002)
        if glass.any():
            point = p[glass][p[glass, 1].argmax()]
            if -point[1] - c.half[1] < .0015:
                positions.append(point[2] * 1000)
    assert positions and np.ptp(positions) > 15, (path, 'insufficient swipe')
    print(path, 'min mm', round(min(margins), 3), 'swipe mm', round(np.ptp(positions), 2))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit('Pass paths to generated --rig sms2 GLBs without an embedded phone')
    for arg in sys.argv[1:]:
        check(Path(arg))
