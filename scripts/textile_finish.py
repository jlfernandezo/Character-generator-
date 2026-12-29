"""Material response in the shared SMS2 atlas. Roughness is linear."""

FABRICS = ('Algodón', 'Chino', 'Sarga verde petróleo', 'Alta visibilidad',
           'Lona índigo', 'Bufanda', 'Puños')


def is_fabric(name):
    return name.split('.')[0] in FABRICS


def gloss_limit(name):
    # mask() stores the complement of the minimum roughness.
    if is_fabric(name):
        return .17
    return .46 if name == 'Piel' else 1
