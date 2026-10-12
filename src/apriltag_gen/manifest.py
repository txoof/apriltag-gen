"""Per-tag real-world position manifest, alongside a generated PDF.

Positions are the black square's centre, in millimetres, in the same frame
`sheet.py` draws in: (0, 0) at the bottom-left corner of the page, y
increasing upward (PDF convention), the same axis a ruler laid on the
printed page's bottom-left corner would read.

`size_mm` is the nominal design size the sheet was generated at, not a
measured one — printers can still rescale a page, which is exactly what the
ruler on page 1 is for.
"""

import json
from dataclasses import asdict, dataclass

from . import labelsheet
from .sheet import paginate, tag_footprint


@dataclass(frozen=True)
class TagPosition:
    id: int
    page: int
    center_x_mm: float
    center_y_mm: float
    size_mm: float


def build_manifest(family, tag_ids, tag_mm, gap_mm, page_mm, paper_name,
                    first_grid, other_grid):
    """Compute every tag's page and page-relative centre position.

    Reuses `paginate` and `tag_footprint` — the same functions
    `sheet.build_pdf` draws with — so a tag's manifest entry cannot drift
    from where it was actually drawn.
    """
    pages = paginate(tag_ids, first_grid.capacity, other_grid.capacity)
    tags = []
    for page_index, ids in enumerate(pages):
        grid = first_grid if page_index == 0 else other_grid
        for slot, tag_id in enumerate(ids):
            column, row = slot % grid.columns, slot // grid.columns
            x_mm, y_mm = tag_footprint(grid, column, row, gap_mm, tag_mm)
            tags.append(TagPosition(
                id=tag_id,
                page=page_index + 1,
                center_x_mm=x_mm + tag_mm / 2.0,
                center_y_mm=y_mm + tag_mm / 2.0,
                size_mm=tag_mm,
            ))
    return {
        "family": family,
        "tag_mm": tag_mm,
        "paper": paper_name,
        "page_mm": list(page_mm),
        "page_count": len(pages),
        "origin": (
            "page bottom-left corner, millimetres, y up (PDF convention); "
            "each tag's x/y is its black square's centre"
        ),
        "tags": [asdict(t) for t in tags],
    }


def write_manifest(path, manifest):
    with open(path, "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")


def build_label_manifest(family, tag_ids, tag_mm, gap_mm, sheet, margin_mm,
                         skip):
    """Like `build_manifest`, for one tag per label on a label sheet.

    Reuses `labelsheet.label_pages` and `labelsheet.place`, the functions
    `labelsheet.build_label_pdf` draws with.
    """
    pages = labelsheet.label_pages(tag_ids, sheet, skip)
    tags = []
    for page_index, slots in enumerate(pages):
        for index, tag_id in slots:
            spot = labelsheet.place(sheet, index, tag_mm, gap_mm, margin_mm,
                                    "", label=False)
            tags.append(TagPosition(
                id=tag_id,
                page=page_index + 1,
                center_x_mm=spot.tag_x_mm + tag_mm / 2.0,
                center_y_mm=spot.tag_y_mm + tag_mm / 2.0,
                size_mm=tag_mm,
            ))
    return {
        "family": family,
        "tag_mm": tag_mm,
        "paper": sheet.paper_name,
        "label_sheet": sheet.part,
        "page_mm": list(labelsheet.page_mm(sheet)),
        "page_count": len(pages),
        "origin": (
            "page bottom-left corner, millimetres, y up (PDF convention); "
            "each tag's x/y is its black square's centre"
        ),
        "tags": [asdict(t) for t in tags],
    }
