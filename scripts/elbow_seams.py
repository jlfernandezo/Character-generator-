"""Match two sections of the same surface at the elbow."""


def pairs(by_key):
    for (section, material), upper in by_key.items():
        if not section.startswith('09 Mangas '):
            continue
        lower = '10 Antebrazos ' if material == 'Piel' else '09 Puño '
        other = by_key.get((lower + section[-1], material))
        if other is not None:
            yield upper, other
