"""Paper sizes, portrait.

Sizes are stored in whole PostScript points, the values printer drivers
(PPD files) use, not in exact millimetres. macOS Preview only defaults its
print dialog to 100% when the PDF page matches its paper size exactly;
anything else, even A4 written as 595.2756 x 841.8898 pt, gets "Scale to
Fit", which shrinks every tag to the printer's printable area (94-96% on
the HP LaserJets tested). The rounding moves the page edge by at most
0.2 mm and never changes the size of anything drawn on it.
"""

from .units import MM_PER_INCH

A_SERIES = {
    "a0": (2384, 3370),
    "a1": (1684, 2384),
    "a2": (1191, 1684),
    "a3": (842, 1191),
    "a4": (595, 842),
    "a5": (420, 595),
    "a6": (297, 420),
}

# The 8.5x11 inch family and its relatives; whole inches are whole points.
US_SERIES = {
    "letter": (612, 792),       # 8.5 x 11 in
    "half-letter": (396, 612),  # 5.5 x 8.5 in
    "legal": (612, 1008),       # 8.5 x 14 in
    "tabloid": (792, 1224),     # 11 x 17 in
}

SIZES = {**A_SERIES, **US_SERIES}

ALIASES = {
    "8.5x11": "letter",
    "us": "letter",
    "ansi-a": "letter",
    "ledger": "tabloid",
    "ansi-b": "tabloid",
    "statement": "half-letter",
}


def page_size_pt(name, landscape=False):
    """Return (width_pt, height_pt) for a paper name, as whole points."""
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    if key not in SIZES:
        raise ValueError(
            f"unknown paper {name!r}; choose from {', '.join(sorted(SIZES))}"
        )
    width, height = SIZES[key]
    return (height, width) if landscape else (width, height)


def page_size(name, landscape=False):
    """Return (width_mm, height_mm) for a paper name."""
    return tuple(pt * MM_PER_INCH / 72.0
                 for pt in page_size_pt(name, landscape))
