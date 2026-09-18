"""Length parsing. Everything inside the generator is millimetres."""

import re

MM_PER_INCH = 25.4
PT_PER_MM = 72.0 / MM_PER_INCH

_SUFFIXES = {
    "mm": 1.0,
    "cm": 10.0,
    "m": 1000.0,
    "in": MM_PER_INCH,
    '"': MM_PER_INCH,
    "inch": MM_PER_INCH,
    "inches": MM_PER_INCH,
    "pt": MM_PER_INCH / 72.0,
}

_PATTERN = re.compile(r'^\s*([0-9]*\.?[0-9]+)\s*([a-z"]*)\s*$', re.IGNORECASE)


def parse_length(text):
    """Parse '30', '30mm', '1.25in', '3 cm', '0.5"' into millimetres.

    A bare number is millimetres.
    """
    match = _PATTERN.match(str(text))
    if not match:
        raise ValueError(f"cannot read {text!r} as a length")
    value, suffix = match.groups()
    suffix = suffix.lower()
    if suffix and suffix not in _SUFFIXES:
        raise ValueError(
            f"unknown unit {suffix!r} in {text!r}; "
            f"use one of {', '.join(sorted(k for k in _SUFFIXES if k.isalpha()))}"
        )
    mm = float(value) * _SUFFIXES.get(suffix, 1.0)
    if mm <= 0:
        raise ValueError(f"length must be positive, got {text!r}")
    return mm


def mm_to_pt(mm):
    return mm * PT_PER_MM
