import re
from pathlib import Path

import pytest
import reportlab.rl_config

# Uncompressed page streams so the tests can measure what was actually drawn.
reportlab.rl_config.pageCompression = 0

PT_PER_MM = 72.0 / 25.4

_RECT = re.compile(r"([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) re")
_LINE = re.compile(r"([-\d.]+) ([-\d.]+) m ([-\d.]+) ([-\d.]+) l")


@pytest.fixture
def read_rects():
    """All rectangles in a PDF as (x, y, w, h) tuples in millimetres."""

    def _read(path):
        text = open(path, "rb").read().decode("latin-1")
        return [
            tuple(float(v) / PT_PER_MM for v in match.groups())
            for match in _RECT.finditer(text)
        ]

    return _read


@pytest.fixture
def read_lines():
    """All line segments in a PDF as (x1, y1, x2, y2) tuples in millimetres."""

    def _read(path):
        text = open(path, "rb").read().decode("latin-1")
        return [
            tuple(float(v) / PT_PER_MM for v in match.groups())
            for match in _LINE.finditer(text)
        ]

    return _read


TEMPLATE_DIR = Path(__file__).parent / "data"


@pytest.fixture
def label_templates(monkeypatch):
    """Point template lookups at the test fixture: no network, no cache."""
    from apriltag_gen import templates

    real = templates.template_paths
    monkeypatch.setattr(templates, "template_paths",
                        lambda directory=None: real(TEMPLATE_DIR))
    return TEMPLATE_DIR
