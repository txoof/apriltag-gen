"""Turn a range of tags into a printable PDF.

Coordinates here are millimetres with the origin at the bottom-left of the
page, matching PDF convention; `mm_to_pt` converts on the way into reportlab.
"""

from dataclasses import dataclass

from reportlab.pdfgen import canvas

from .tags import black_runs, tag_bits
from .units import MM_PER_INCH, mm_to_pt

HEADER_HEIGHT_MM = 10.0
FOOTER_HEIGHT_MM = 6.0
RULER_BLOCK_MM = 34.0
LABEL_HEIGHT_MM = 3.6
TITLE_LINE_MM = 4.2  # extra header height for the optional title line

GUIDE_GREY = 0.78


def header_reserved_mm(title):
    """Header height to reserve at the top of a page, given an optional title."""
    return HEADER_HEIGHT_MM + (TITLE_LINE_MM if title else 0.0)


@dataclass(frozen=True)
class Grid:
    """Where tags go on one page."""

    columns: int
    rows: int
    pitch_x_mm: float
    pitch_y_mm: float
    origin_x_mm: float      # left edge of the leftmost block
    top_y_mm: float         # top edge of the first row of blocks

    @property
    def capacity(self):
        return self.columns * self.rows


def plan_grid(page_mm, tag_mm, gap_mm, margin_mm, label, reserved_top_mm):
    """Fit as many tag blocks as possible into the space left on a page."""
    page_w, page_h = page_mm
    pitch_x = tag_mm + 2 * gap_mm
    pitch_y = tag_mm + 2 * gap_mm + (LABEL_HEIGHT_MM if label else 0.0)

    usable_w = page_w - 2 * margin_mm
    top_y = page_h - margin_mm - reserved_top_mm
    usable_h = top_y - margin_mm - FOOTER_HEIGHT_MM

    columns = int(usable_w // pitch_x)
    rows = int(usable_h // pitch_y)
    if columns < 1 or rows < 1:
        return Grid(0, 0, pitch_x, pitch_y, margin_mm, top_y)

    origin_x = margin_mm + (usable_w - columns * pitch_x) / 2.0
    return Grid(columns, rows, pitch_x, pitch_y, origin_x, top_y)


def draw_tag(pdf, family, tag_id, x_mm, y_mm, size_mm):
    """Draw one tag with its black outer square at (x, y), size_mm across."""
    rows = tag_bits(family, tag_id)
    cells = len(rows)
    cell = size_mm / cells

    pdf.saveState()
    pdf.setFillGray(0.0)
    for row, start, length in black_runs(rows):
        # Row 0 of the bitmap is the top of the tag; PDF y grows upward.
        pdf.rect(
            mm_to_pt(x_mm + start * cell),
            mm_to_pt(y_mm + size_mm - (row + 1) * cell),
            mm_to_pt(length * cell),
            mm_to_pt(cell),
            stroke=0,
            fill=1,
        )
    pdf.restoreState()


def tag_footprint(grid, column, row, gap_mm, tag_mm):
    """The black square's (x_mm, y_mm) bottom-left corner for a grid slot.

    Single source of truth for where a tag lands, shared by `draw_block`
    and the position manifest so the two cannot disagree.
    """
    left = grid.origin_x_mm + column * grid.pitch_x_mm
    top = grid.top_y_mm - row * grid.pitch_y_mm
    return left + gap_mm, top - gap_mm - tag_mm


def draw_block(pdf, family, tag_id, grid, column, row, tag_mm, gap_mm,
               label=True, guides=True):
    """Draw one grid cell: cut guide, tag, caption."""
    left = grid.origin_x_mm + column * grid.pitch_x_mm
    top = grid.top_y_mm - row * grid.pitch_y_mm
    bottom = top - grid.pitch_y_mm

    if guides:
        pdf.saveState()
        pdf.setStrokeGray(GUIDE_GREY)
        pdf.setLineWidth(0.25)
        pdf.rect(
            mm_to_pt(left), mm_to_pt(bottom),
            mm_to_pt(grid.pitch_x_mm), mm_to_pt(grid.pitch_y_mm),
            stroke=1, fill=0,
        )
        pdf.restoreState()

    tag_x, tag_y = tag_footprint(grid, column, row, gap_mm, tag_mm)
    draw_tag(pdf, family, tag_id, tag_x, tag_y, tag_mm)

    if label:
        pdf.setFillGray(0.0)
        pdf.setFont("Helvetica", 6)
        pdf.drawCentredString(
            mm_to_pt(left + grid.pitch_x_mm / 2.0),
            mm_to_pt(bottom + gap_mm / 2.0 + 0.4),
            f"{family.removeprefix('tag')} #{tag_id}",
        )


def draw_ruler(pdf, x_mm, y_mm, width_mm):
    """A millimetre scale and an inch scale, for checking print scaling.

    Returns nothing; occupies RULER_BLOCK_MM of height below y_mm.
    """
    # Round both scales down to whole units so the end label is a round
    # number that is easy to check against a real ruler.
    mm_span = max(10, min(int(width_mm) - 4, 200) // 10 * 10)
    inches = max(1, min(int((width_mm - 4) / MM_PER_INCH), 8))
    inch_span_16ths = inches * 16

    pdf.saveState()
    pdf.setStrokeGray(0.0)
    pdf.setLineWidth(0.4)

    # --- millimetre scale, ticks upward from its baseline ---
    mm_base = y_mm - 14.0
    pdf.line(mm_to_pt(x_mm), mm_to_pt(mm_base),
             mm_to_pt(x_mm + mm_span), mm_to_pt(mm_base))
    for i in range(mm_span + 1):
        if i % 10 == 0:
            length = 5.5
        elif i % 5 == 0:
            length = 3.2
        else:
            length = 1.8
        pdf.line(mm_to_pt(x_mm + i), mm_to_pt(mm_base),
                 mm_to_pt(x_mm + i), mm_to_pt(mm_base + length))
    pdf.setFont("Helvetica", 5.5)
    pdf.setFillGray(0.0)
    for i in range(0, mm_span + 1, 10):
        pdf.drawCentredString(mm_to_pt(x_mm + i), mm_to_pt(mm_base + 6.4), str(i))
    pdf.setFont("Helvetica", 6)
    pdf.drawString(mm_to_pt(x_mm + mm_span + 3), mm_to_pt(mm_base + 0.6), "mm")

    # --- inch scale, ticks downward from its baseline ---
    in_base = y_mm - 18.0
    in_width = inch_span_16ths / 16.0 * MM_PER_INCH
    pdf.line(mm_to_pt(x_mm), mm_to_pt(in_base),
             mm_to_pt(x_mm + in_width), mm_to_pt(in_base))
    for i in range(inch_span_16ths + 1):
        if i % 16 == 0:
            length = 5.5
        elif i % 8 == 0:
            length = 4.0
        elif i % 4 == 0:
            length = 3.0
        else:
            length = 1.8
        pos = x_mm + i / 16.0 * MM_PER_INCH
        pdf.line(mm_to_pt(pos), mm_to_pt(in_base),
                 mm_to_pt(pos), mm_to_pt(in_base - length))
    pdf.setFont("Helvetica", 5.5)
    for i in range(0, inch_span_16ths + 1, 16):
        pdf.drawCentredString(
            mm_to_pt(x_mm + i / 16.0 * MM_PER_INCH),
            mm_to_pt(in_base - 9.4),
            str(i // 16),
        )
    pdf.setFont("Helvetica", 6)
    pdf.drawString(mm_to_pt(x_mm + in_width + 3), mm_to_pt(in_base - 2.2), "inches")

    pdf.setFont("Helvetica", 6.5)
    pdf.drawString(
        mm_to_pt(x_mm), mm_to_pt(y_mm - 31.0),
        f"Check with a ruler: the {mm_span} mm mark must be {mm_span} mm from 0, "
        f"and the {inches} in mark must be {inches} in from 0. "
        "If not, the print was scaled and the tags are the wrong size.",
    )
    pdf.restoreState()


def draw_header(pdf, page_mm, margin_mm, family, tag_mm, paper_name,
                first_id, last_id, page_number, page_total, title=None):
    page_w, page_h = page_mm
    top = page_h - margin_mm
    pdf.saveState()
    pdf.setFillGray(0.0)

    y = top - 3.2
    if title:
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(mm_to_pt(margin_mm), mm_to_pt(y), title)
        y -= TITLE_LINE_MM

    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(
        mm_to_pt(margin_mm), mm_to_pt(y),
        f"AprilTag {family.removeprefix('tag')} — {tag_mm:g} mm black square "
        f"— ids {first_id}–{last_id} — {paper_name} "
        f"— page {page_number} of {page_total}",
    )
    y -= 4.2
    pdf.setFont("Helvetica", 7)
    pdf.drawString(
        mm_to_pt(margin_mm), mm_to_pt(y),
        "PRINT AT 100% / ACTUAL SIZE. Turn off 'fit to page', 'shrink oversized "
        "pages' and 'scale to paper'. Size is measured across the black square, "
        "not the white margin.",
    )
    pdf.restoreState()


def draw_footer(pdf, page_mm, margin_mm, page_number, page_total):
    page_w, _ = page_mm
    pdf.saveState()
    pdf.setFillGray(0.35)
    pdf.setFont("Helvetica", 6.5)
    pdf.drawRightString(
        mm_to_pt(page_w - margin_mm), mm_to_pt(margin_mm),
        f"page {page_number} of {page_total}",
    )
    pdf.restoreState()


def paginate(tag_ids, first_page_capacity, page_capacity):
    """Split ids into per-page lists."""
    if first_page_capacity < 1 or page_capacity < 1:
        raise ValueError(
            "no tags fit on the page — reduce --size or --margin, "
            "or use a larger paper"
        )
    pages = []
    remaining = list(tag_ids)
    capacity = first_page_capacity
    while remaining:
        pages.append(remaining[:capacity])
        remaining = remaining[capacity:]
        capacity = page_capacity
    return pages


def build_pdf(path, family, tag_ids, tag_mm, gap_mm, margin_mm, page_mm,
              paper_name, label=True, guides=True, ruler=True, title=None):
    """Write the sheet and return (page_count, first_page_grid, other_grid)."""
    header_mm = header_reserved_mm(title)
    reserved_first = header_mm + (RULER_BLOCK_MM if ruler else 0.0)
    first_grid = plan_grid(page_mm, tag_mm, gap_mm, margin_mm, label,
                           reserved_first)
    other_grid = plan_grid(page_mm, tag_mm, gap_mm, margin_mm, label,
                           header_mm)

    pages = paginate(tag_ids, first_grid.capacity, other_grid.capacity)

    pdf = canvas.Canvas(str(path), pagesize=(mm_to_pt(page_mm[0]),
                                             mm_to_pt(page_mm[1])))
    pdf.setTitle(f"AprilTag {family.removeprefix('tag')} {tag_mm:g}mm")
    # Ask viewers to default the print dialog to 100% rather than "fit to
    # page"; drivers report a printable area smaller than the paper, and
    # fitting a full page into it silently shrinks every tag (~96% on A4).
    pdf.setViewerPreference("PrintScaling", "None")

    for index, ids in enumerate(pages):
        grid = first_grid if index == 0 else other_grid
        draw_header(pdf, page_mm, margin_mm, family, tag_mm, paper_name,
                    ids[0], ids[-1], index + 1, len(pages), title=title)
        if index == 0 and ruler:
            draw_ruler(pdf, margin_mm, page_mm[1] - margin_mm - header_mm,
                       page_mm[0] - 2 * margin_mm)
        for slot, tag_id in enumerate(ids):
            draw_block(pdf, family, tag_id, grid,
                       slot % grid.columns, slot // grid.columns,
                       tag_mm, gap_mm, label=label, guides=guides)
        draw_footer(pdf, page_mm, margin_mm, index + 1, len(pages))
        pdf.showPage()

    pdf.save()
    return len(pages), first_grid, other_grid
