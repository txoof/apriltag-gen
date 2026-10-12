"""One tag per label on a die-cut label sheet.

Each tag sits left-justified and vertically centred in its label, inside a
safety margin that absorbs paper-feed slop and errors in the template data
(which can be a millimetre or more out; see `templates`). Those errors move
a tag but never resize it: the tag is still drawn at exactly `tag_mm`.

The id caption goes under the tag in small print when there is room inside
the margin, otherwise to the right of the tag, otherwise it is left off.
The quiet zone around the tag is always kept clear.

Coordinates here are millimetres in the PDF frame, origin at the bottom-left
of the page, y up; the gLabels top-down frame is converted once, in
`label_box`.
"""

import math
from dataclasses import dataclass

from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .sheet import GUIDE_GREY, draw_tag, paginate
from .units import MM_PER_INCH, mm_to_pt

DEFAULT_LABEL_MARGIN_MM = 2.0
CAPTION_FONT = "Helvetica"
CAPTION_PT = 6.0
CAPTION_UNDER_MM = 3.0   # space a caption needs below the quiet zone
CAPTION_PAD_MM = 1.0     # space between quiet zone and a caption to the right

PT_TO_MM = MM_PER_INCH / 72.0


@dataclass(frozen=True)
class Placement:
    """Where one tag and its caption go inside one label."""

    tag_x_mm: float          # black square, bottom-left corner
    tag_y_mm: float
    caption: str             # "under", "right" or "none"
    caption_x_mm: float      # caption anchor: centre for under, left for right
    caption_y_mm: float      # baseline


def caption_text(family, tag_id):
    return f"{family.removeprefix('tag')} #{tag_id}"


def page_mm(sheet):
    return tuple(v * PT_TO_MM for v in sheet.page_pt)


def label_box(sheet, index):
    """(left, bottom, width, height) of label `index` in the PDF frame."""
    left, top = sheet.origins_mm[index]
    page_h = page_mm(sheet)[1]
    return left, page_h - top - sheet.label_h_mm, sheet.label_w_mm, sheet.label_h_mm


def effective_margin_mm(sheet, margin_mm):
    """The margin, widened if needed so the inner box clears rounded corners.

    A box inset by m from the edges has its corner on a rounded corner of
    radius r when m = r * (1 - 1/sqrt(2)).
    """
    return max(margin_mm, sheet.round_mm * (1.0 - 1.0 / math.sqrt(2.0)))


def max_tag_mm(sheet, margin_mm, gap_mm=None, cells=None):
    """Largest tag that fits; with gap_mm=None the quiet zone is one cell."""
    m = effective_margin_mm(sheet, margin_mm)
    room = min(sheet.label_w_mm, sheet.label_h_mm) - 2 * m
    if gap_mm is None:
        return room * cells / (cells + 2)
    return room - 2 * gap_mm


def check_fit(sheet, tag_mm, gap_mm, margin_mm, cells):
    """Raise ValueError naming the largest size that fits, if this does not."""
    m = effective_margin_mm(sheet, margin_mm)
    block = tag_mm + 2 * gap_mm
    if block <= sheet.label_w_mm - 2 * m and block <= sheet.label_h_mm - 2 * m:
        return
    one_cell = gap_mm == tag_mm / cells
    largest = max_tag_mm(sheet, margin_mm, None if one_cell else gap_mm, cells)
    raise ValueError(
        f"a {tag_mm:g} mm tag with its {gap_mm:.2f} mm quiet zone does not fit "
        f"a {sheet.label_w_mm:.1f} x {sheet.label_h_mm:.1f} mm {sheet.part} "
        f"label inside a {m:.1f} mm safety margin; the largest that fits is "
        f"{math.floor(largest * 10) / 10:g} mm"
    )


def place(sheet, index, tag_mm, gap_mm, margin_mm, caption, label=True):
    """Where the tag in label `index` goes. Shared by drawing and manifest."""
    left, bottom, width, height = label_box(sheet, index)
    m = effective_margin_mm(sheet, margin_mm)

    tag_x = left + m + gap_mm
    tag_y = bottom + (height - tag_mm) / 2.0
    block_bottom = tag_y - gap_mm
    block_right = tag_x + tag_mm + gap_mm

    if not label:
        return Placement(tag_x, tag_y, "none", 0.0, 0.0)

    if block_bottom - (bottom + m) >= CAPTION_UNDER_MM:
        return Placement(tag_x, tag_y, "under", tag_x + tag_mm / 2.0,
                         block_bottom - CAPTION_UNDER_MM + 0.8)

    text_w = stringWidth(caption, CAPTION_FONT, CAPTION_PT) * PT_TO_MM
    if left + width - m - (block_right + CAPTION_PAD_MM) >= text_w:
        return Placement(tag_x, tag_y, "right", block_right + CAPTION_PAD_MM,
                         bottom + height / 2.0 - CAPTION_PT * PT_TO_MM * 0.35)

    return Placement(tag_x, tag_y, "none", 0.0, 0.0)


def draw_outline(pdf, sheet, index):
    left, bottom, width, height = label_box(sheet, index)
    pdf.saveState()
    pdf.setStrokeGray(GUIDE_GREY)
    pdf.setLineWidth(0.25)
    pdf.roundRect(mm_to_pt(left), mm_to_pt(bottom), mm_to_pt(width),
                  mm_to_pt(height), mm_to_pt(sheet.round_mm), stroke=1, fill=0)
    pdf.restoreState()


def draw_caption(pdf, placement, text):
    if placement.caption == "none":
        return
    pdf.saveState()
    pdf.setFillGray(0.0)
    pdf.setFont(CAPTION_FONT, CAPTION_PT)
    x, y = mm_to_pt(placement.caption_x_mm), mm_to_pt(placement.caption_y_mm)
    if placement.caption == "under":
        pdf.drawCentredString(x, y, text)
    else:
        pdf.drawString(x, y, text)
    pdf.restoreState()


def label_pages(tag_ids, sheet, skip):
    """Split ids into per-sheet lists of (label index, id)."""
    if not 0 <= skip < sheet.capacity:
        raise ValueError(
            f"--skip must be within 0..{sheet.capacity - 1} for {sheet.part}"
        )
    pages = paginate(tag_ids, sheet.capacity - skip, sheet.capacity)
    return [
        list(zip(range(skip if n == 0 else 0, sheet.capacity), ids))
        for n, ids in enumerate(pages)
    ]


def build_label_pdf(path, family, tag_ids, tag_mm, gap_mm, sheet, cells,
                    margin_mm=DEFAULT_LABEL_MARGIN_MM, skip=0, label=True,
                    outlines=False):
    """Write one tag per label; return (pages, caption placements used)."""
    check_fit(sheet, tag_mm, gap_mm, margin_mm, cells)
    pages = label_pages(tag_ids, sheet, skip)

    pdf = canvas.Canvas(str(path), pagesize=sheet.page_pt)
    pdf.setTitle(f"AprilTag {family.removeprefix('tag')} {tag_mm:g}mm "
                 f"on {sheet.part}")
    # See sheet.build_pdf: Chrome and Acrobat honour this, Preview does not.
    pdf.setViewerPreference("PrintScaling", "None")

    captions = set()
    for slots in pages:
        if outlines:
            for index in range(sheet.capacity):
                draw_outline(pdf, sheet, index)
        for index, tag_id in slots:
            text = caption_text(family, tag_id)
            spot = place(sheet, index, tag_mm, gap_mm, margin_mm, text, label)
            draw_tag(pdf, family, tag_id, spot.tag_x_mm, spot.tag_y_mm, tag_mm)
            draw_caption(pdf, spot, text)
            captions.add(spot.caption)
        pdf.showPage()

    pdf.save()
    return len(pages), captions
