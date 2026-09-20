"""Turn arbitrary text into a filename-safe token."""

import re

_NON_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """'Corner Set A (rev. 2)' -> 'corner-set-a-rev-2'."""
    return _NON_SLUG.sub("-", text.strip().lower()).strip("-")
