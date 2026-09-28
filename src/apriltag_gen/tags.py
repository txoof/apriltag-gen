"""Tag bitmaps, as rows of black/white cells.

`moms_apriltag` returns a square uint8 array whose outer ring is the black
border; the white quiet zone is not part of it. That outer black square is
what a detector's `tag_size` refers to, so it is what we scale to the
requested size.
"""

from moms_apriltag import TagGenerator2

# Only the v2 families are offered. TagGenerator3's output for the v3
# "standard"/"circle" families does not have the expected white outer ring,
# so those are left out rather than shipped wrong.
FAMILIES = ("tag16h5", "tag25h9", "tag36h10", "tag36h11")

_generators = {}


def normalise_family(name):
    """Accept '36h11' as well as 'tag36h11'."""
    candidate = name if name.startswith("tag") else f"tag{name}"
    candidate = candidate.lower()
    if candidate not in FAMILIES:
        raise ValueError(
            f"unknown family {name!r}; choose from "
            f"{', '.join(f.removeprefix('tag') for f in FAMILIES)}"
        )
    return candidate


def _generator(family):
    if family not in _generators:
        _generators[family] = TagGenerator2(family)
    return _generators[family]


def max_id(family):
    """Highest usable tag id in the family."""
    return _generator(normalise_family(family)).max_id - 1


def tag_bits(family, tag_id):
    """Return the tag as a tuple of row strings of '#' (black) and '.' (white).

    The returned square includes the black border ring and nothing else, so
    len(rows) is the tag's width in cells.
    """
    family = normalise_family(family)
    gen = _generator(family)
    if not 0 <= tag_id <= max_id(family):
        raise ValueError(
            f"tag id {tag_id} out of range for {family} (0..{max_id(family)})"
        )
    array = gen.generate(tag_id)
    return tuple(
        "".join("#" if value == 0 else "." for value in row) for row in array
    )


def payload_bits(family, tag_id):
    """Return the interior payload as rows of 0/1 ints, border excluded.

    1 = white cell, 0 = black cell -- the codeword's own bit convention (see
    the tag36h11 id 0 codeword 0xd5d628584 pinned in the test suite).
    """
    rows = tag_bits(family, tag_id)
    return tuple(
        tuple(0 if cell == "#" else 1 for cell in row[1:-1])
        for row in rows[1:-1]
    )


def black_runs(rows):
    """Yield (row_index, start_col, length) for each horizontal run of black.

    Merging runs keeps the PDF small: a 36h11 tag drops from 64 rectangles to
    around 20.
    """
    for y, row in enumerate(rows):
        col = 0
        while col < len(row):
            if row[col] == "#":
                start = col
                while col < len(row) and row[col] == "#":
                    col += 1
                yield y, start, col - start
            else:
                col += 1
