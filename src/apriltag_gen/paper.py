"""Paper sizes, in millimetres (width, height) portrait."""

A_SERIES = {
    "a0": (841.0, 1189.0),
    "a1": (594.0, 841.0),
    "a2": (420.0, 594.0),
    "a3": (297.0, 420.0),
    "a4": (210.0, 297.0),
    "a5": (148.0, 210.0),
    "a6": (105.0, 148.0),
}

# The 8.5x11 inch family and its relatives.
US_SERIES = {
    "letter": (215.9, 279.4),      # 8.5 x 11 in
    "half-letter": (139.7, 215.9),  # 5.5 x 8.5 in
    "legal": (215.9, 355.6),        # 8.5 x 14 in
    "tabloid": (279.4, 431.8),      # 11 x 17 in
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


def page_size(name, landscape=False):
    """Return (width_mm, height_mm) for a paper name."""
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    if key not in SIZES:
        raise ValueError(
            f"unknown paper {name!r}; choose from {', '.join(sorted(SIZES))}"
        )
    width, height = SIZES[key]
    return (height, width) if landscape else (width, height)
