"""Label sheet layouts from the gLabels template database.

gLabels (https://github.com/j-evins/glabels-qt) maintains the most complete
open list of label products. Its template files are GPL-3.0, so they are not
shipped with this package: they are downloaded from a pinned commit on first
use, checked against known SHA-256 digests, and cached locally.

The data is community-measured, rounded to whole points in places, and can
disagree with other sources by a millimetre or more. Callers should keep the
tag well inside each label rather than trust the edges to the tenth of a
millimetre; `labelsheet` does this with a safety margin.

Coordinates here are millimetres in the gLabels frame: origin at the top-left
corner of the sheet, y increasing downward.
"""

import hashlib
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from . import paper
from .units import MM_PER_INCH

GLABELS_COMMIT = "37901c153cf7f3abffe4e9355e00755d2b152b5b"
GLABELS_URL = (
    "https://raw.githubusercontent.com/j-evins/glabels-qt/"
    f"{GLABELS_COMMIT}/templates/{{name}}"
)
TEMPLATE_FILES = {
    "avery-iso-templates.xml":
        "619846d93a45fda694b901dff94e3367b171c148e196ee9b19ab2dfb0b577ba0",
    "avery-us-templates.xml":
        "c62a2c00814eb78846fa15e3f9d41bd188ff24bc4eb4eedc2dbf13a6800f73cb",
    "avery-other-templates.xml":
        "fb33b05d40f3b39c179fab122de80a4424b603e45f5564c69e131852c2f2c2f1",
}

# gLabels paper names -> our paper names, so the page gets our whole-point
# size (see paper.py) instead of an exact-mm one that Preview would rescale.
_PAPERS = {"a4": "a4", "us-letter": "letter"}

_LENGTH = re.compile(r"^\s*(-?[0-9]*\.?[0-9]+)\s*(pt|mm|cm|in)?\s*$")
_TO_MM = {None: MM_PER_INCH / 72.0, "pt": MM_PER_INCH / 72.0,
          "mm": 1.0, "cm": 10.0, "in": MM_PER_INCH}


@dataclass(frozen=True)
class LabelSheet:
    """One label product: its paper and where every label sits on it."""

    part: str
    description: str
    paper_name: str          # one of paper.SIZES, or "custom"
    page_pt: tuple           # (width, height) of the PDF page, points
    label_w_mm: float
    label_h_mm: float
    round_mm: float          # corner radius of the label
    origins_mm: tuple        # (left, top) of each label, reading order

    @property
    def capacity(self):
        return len(self.origins_mm)


def _length_mm(text):
    """A gLabels length ('180.2', '2.625in', '63.5mm', '9pt') in mm."""
    match = _LENGTH.match(text or "")
    if not match:
        raise ValueError(f"cannot read gLabels length {text!r}")
    value, unit = match.groups()
    return float(value) * _TO_MM[unit]


def cache_dir():
    """Where downloaded templates live, per pinned commit."""
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "apriltag-gen" / "glabels" / GLABELS_COMMIT[:12]


def _fetch(name, digest, directory):
    path = directory / name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        return path
    url = GLABELS_URL.format(name=name)
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            data = response.read()
    except OSError as error:
        raise ValueError(
            f"cannot download label templates from {url}: {error}. "
            "They are needed once, then cached in "
            f"{directory}"
        ) from error
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"downloaded {name} does not match its pinned checksum")
    directory.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(path)
    return path


def template_paths(directory=None):
    """Paths of the template files, downloading any that are missing.

    A `directory` given explicitly is read as-is with no download or checksum
    check, which is how the tests supply their own small template file.
    """
    if directory is not None:
        return sorted(Path(directory).glob("*.xml"))
    directory = cache_dir()
    return [_fetch(name, digest, directory)
            for name, digest in TEMPLATE_FILES.items()]


def _key(part):
    return part.strip().upper()


def _parse_sheet(part, template):
    description = template.get("_description") or template.get("description") or ""
    size = (template.get("size") or "").lower()
    if size in _PAPERS:
        paper_name = _PAPERS[size]
        page_pt = paper.page_size_pt(paper_name)
    elif size == "other":
        paper_name = "custom"
        page_pt = tuple(_length_mm(template.get(k)) / MM_PER_INCH * 72.0
                        for k in ("width", "height"))
    else:
        raise ValueError(f"{part}: unsupported paper size {size!r}")

    shapes = [c for c in template if c.tag.startswith("Label-")]
    if len(shapes) != 1 or shapes[0].tag != "Label-rectangle":
        kinds = ", ".join(c.tag.removeprefix("Label-") for c in shapes) or "none"
        raise ValueError(
            f"{part}: only rectangular labels are supported (this one is {kinds})"
        )
    label = shapes[0]
    width = _length_mm(label.get("width"))
    height = _length_mm(label.get("height"))
    round_mm = _length_mm(label.get("round", "0"))

    origins = []
    for layout in label.findall("Layout"):
        nx, ny = int(layout.get("nx")), int(layout.get("ny"))
        x0, y0 = _length_mm(layout.get("x0")), _length_mm(layout.get("y0"))
        dx = _length_mm(layout.get("dx", "0"))
        dy = _length_mm(layout.get("dy", "0"))
        for row in range(ny):
            for column in range(nx):
                origins.append((x0 + column * dx, y0 + row * dy))
    if not origins:
        raise ValueError(f"{part}: template has no label layout")
    # Reading order across layouts too: top to bottom, then left to right.
    origins.sort(key=lambda o: (round(o[1], 3), round(o[0], 3)))

    return LabelSheet(part, description, paper_name, page_pt,
                      width, height, round_mm, tuple(origins))


def _load_templates(directory=None):
    templates = {}
    for path in template_paths(directory):
        for template in ET.parse(path).getroot().iter("Template"):
            if template.get("brand", "").lower() != "avery":
                continue
            templates[_key(template.get("part", ""))] = template
    return templates


def _resolve(templates, key):
    """Follow equiv= links from a part to the template that defines it."""
    seen = []
    while key in templates and templates[key].get("equiv"):
        if key in seen:
            raise ValueError(f"equiv loop in templates ({' -> '.join(seen)})")
        seen.append(key)
        key = _key(templates[key].get("equiv"))
    if key not in templates:
        raise KeyError(key)
    return templates[key]


def label_sheet(part, directory=None):
    """Look up an Avery product code, e.g. 'L7161', following equiv= links."""
    key = _key(part)
    key = key.removeprefix("AVERY").strip(" -") if key.startswith("AVERY") else key
    try:
        template = _resolve(_load_templates(directory), key)
    except KeyError:
        raise ValueError(
            f"unknown Avery label sheet {part!r}; "
            "run with --list-label-sheets to see them"
        ) from None
    return _parse_sheet(key, template)


def list_label_sheets(directory=None):
    """Every rectangular Avery sheet that `label_sheet` can lay out."""
    templates = _load_templates(directory)
    sheets = []
    for key in sorted(templates):
        try:
            sheets.append(_parse_sheet(key, _resolve(templates, key)))
        except (KeyError, ValueError):
            continue
    return sheets
