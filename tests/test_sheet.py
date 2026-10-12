"""Geometry tests that measure the PDF that was actually written.

The whole point of the sheet is that 30 mm on the page is 30 mm, so these
assertions read the rectangles back out of the content stream rather than
trusting the layout maths.
"""

import pytest

from apriltag_gen import paper, sheet

# reportlab writes coordinates to five decimal points, so a millimetre
# measured back out of the file can be off by ~2e-5 mm. One micron is a
# tolerance no printer will ever notice and still catches real errors.
TOL = 1e-3

A4 = paper.page_size("a4")
CELL = 30.0 / 8  # a 36h11 tag is 8 cells across
GAP = CELL


def build(tmp_path, ids, **kwargs):
    options = dict(
        family="tag36h11", tag_mm=30.0, gap_mm=GAP, margin_mm=10.0,
        page_mm=A4, paper_name="a4",
    )
    options.update(kwargs)
    path = tmp_path / "sheet.pdf"
    pages, first, other = sheet.build_pdf(path, tag_ids=list(ids), **options)
    return path, pages, first, other


def tag_cells(rects, tag_mm=30.0, cells=8):
    """Rectangles that are one tag cell tall, i.e. the black tag pixels."""
    cell = tag_mm / cells
    return [r for r in rects if r[3] == pytest.approx(cell, abs=TOL)]


def bbox(rects):
    left = min(r[0] for r in rects)
    bottom = min(r[1] for r in rects)
    right = max(r[0] + r[2] for r in rects)
    top = max(r[1] + r[3] for r in rects)
    return left, bottom, right, top


# --- the size promise -------------------------------------------------------

def test_black_square_measures_exactly_the_requested_size(tmp_path, read_rects):
    path, *_ = build(tmp_path, [0])
    left, bottom, right, top = bbox(tag_cells(read_rects(path)))
    assert right - left == pytest.approx(30.0, abs=TOL)
    assert top - bottom == pytest.approx(30.0, abs=TOL)


def test_size_in_inches_is_honoured(tmp_path, read_rects):
    path, *_ = build(tmp_path, [0], tag_mm=25.4, gap_mm=25.4 / 8)
    cells = tag_cells(read_rects(path), tag_mm=25.4)
    left, bottom, right, top = bbox(cells)
    assert right - left == pytest.approx(25.4, abs=TOL)
    assert top - bottom == pytest.approx(25.4, abs=TOL)


def test_tag_is_drawn_right_way_up(tmp_path, read_rects):
    """Bitmap row 0 is the top of the tag, so it must land at the top in PDF."""
    path, *_ = build(tmp_path, [0])
    cells = tag_cells(read_rects(path))
    _, _, _, top = bbox(cells)
    # 36h11 #0 row 1 (second from top) is '#..#.#.#': four separate black runs.
    second_row = [c for c in cells
                  if c[1] + c[3] == pytest.approx(top - CELL, abs=TOL)]
    assert len(second_row) == 4


# --- the whitespace promise -------------------------------------------------

def test_neighbouring_tags_are_separated_by_twice_the_gap(tmp_path, read_rects):
    path, _, grid, _ = build(tmp_path, [0, 1])
    assert grid.columns >= 2
    cells = tag_cells(read_rects(path))
    row_top = max(c[1] + c[3] for c in cells)
    top_row = [c for c in cells if c[1] + c[3] <= row_top + 1e-6
               and c[1] + c[3] > row_top - 30.0 - 1e-6]
    first = [c for c in top_row if c[0] < grid.origin_x_mm + grid.pitch_x_mm]
    second = [c for c in top_row if c[0] >= grid.origin_x_mm + grid.pitch_x_mm]
    separation = min(c[0] for c in second) - max(c[0] + c[2] for c in first)
    assert separation == pytest.approx(2 * GAP, abs=TOL)


def test_quiet_zone_defaults_to_one_cell(tmp_path, read_rects):
    """A one-cell white margin is what AprilTag detection expects."""
    assert GAP == pytest.approx(CELL)
    path, *_ = build(tmp_path, [0])
    left, bottom, right, top = bbox(tag_cells(read_rects(path)))
    assert left - 10.0 >= CELL - 1e-6          # clear of the page margin
    assert A4[0] - 10.0 - right >= CELL - 1e-6


def test_nothing_is_drawn_outside_the_margins(tmp_path, read_rects):
    path, *_ = build(tmp_path, range(0, 60))
    for x, y, w, h in read_rects(path):
        assert x >= 10.0 - 1e-6
        assert y >= 10.0 - 1e-6
        assert x + w <= A4[0] - 10.0 + 1e-6
        assert y + h <= A4[1] - 10.0 + 1e-6


# --- packing ----------------------------------------------------------------

def test_a4_default_packs_25_on_page_one_and_30_after(tmp_path):
    _, pages, first, other = build(tmp_path, range(0, 55))
    assert (first.columns, first.rows) == (5, 5)
    assert (other.columns, other.rows) == (5, 6)
    assert pages == 2


def test_page_one_holds_fewer_tags_because_of_the_ruler(tmp_path):
    _, _, first, other = build(tmp_path, [0])
    assert first.capacity < other.capacity


def test_no_ruler_gives_page_one_the_full_grid(tmp_path):
    _, _, first, other = build(tmp_path, [0], ruler=False)
    assert first.capacity == other.capacity


def test_grid_grows_when_the_tags_shrink(tmp_path):
    _, _, _, big = build(tmp_path, [0], tag_mm=30.0, gap_mm=GAP)
    _, _, _, small = build(tmp_path, [0], tag_mm=15.0, gap_mm=15.0 / 8)
    assert small.capacity > 3 * big.capacity


def test_larger_paper_holds_more(tmp_path):
    _, _, _, a4 = build(tmp_path, [0])
    _, _, _, a3 = build(tmp_path, [0], page_mm=paper.page_size("a3"),
                        paper_name="a3")
    assert a3.capacity >= 2 * a4.capacity


def test_paginate_splits_on_the_right_boundaries():
    pages = sheet.paginate(range(0, 12), first_page_capacity=5,
                           page_capacity=4)
    assert pages == [[0, 1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11]]


def test_paginate_refuses_an_impossible_page():
    with pytest.raises(ValueError, match="no tags fit"):
        sheet.paginate([0], first_page_capacity=0, page_capacity=0)


def test_tag_too_big_for_the_page_is_reported(tmp_path):
    with pytest.raises(ValueError, match="no tags fit"):
        build(tmp_path, [0], tag_mm=400.0, gap_mm=1.0)


# --- the ruler --------------------------------------------------------------

def test_ruler_millimetre_scale_is_true_to_size(tmp_path, read_lines):
    path, *_ = build(tmp_path, [0])
    lines = read_lines(path)
    # The mm baseline is the longest horizontal line on the page.
    horizontals = [l for l in lines if l[1] == pytest.approx(l[3], abs=1e-9)]
    baseline = max(horizontals, key=lambda l: l[2] - l[0])
    length = baseline[2] - baseline[0]
    assert length == pytest.approx(180.0, abs=TOL)  # 190 mm usable, rounded

    ticks = [l for l in lines
             if l[0] == pytest.approx(l[2], abs=1e-9)
             and l[1] == pytest.approx(baseline[1], abs=TOL)]
    assert len(ticks) == 181  # one per millimetre, inclusive
    positions = sorted(t[0] for t in ticks)
    assert positions[0] == pytest.approx(baseline[0], abs=TOL)
    assert positions[-1] == pytest.approx(baseline[0] + 180.0, abs=TOL)
    for index, pos in enumerate(positions):
        assert pos - positions[0] == pytest.approx(index, abs=TOL)


def test_ruler_inch_scale_is_true_to_size(tmp_path, read_lines):
    path, *_ = build(tmp_path, [0])
    lines = read_lines(path)
    horizontals = [l for l in lines if l[1] == pytest.approx(l[3], abs=1e-9)]
    lengths = sorted(l[2] - l[0] for l in horizontals)
    inch_rule = lengths[-2]  # second longest: 7 inches
    assert inch_rule == pytest.approx(7 * 25.4, abs=TOL)


def test_ruler_is_absent_when_switched_off(tmp_path, read_lines):
    path, *_ = build(tmp_path, [0], ruler=False)
    assert read_lines(path) == []


# --- decorations ------------------------------------------------------------

def test_cut_guides_are_one_rectangle_per_tag(tmp_path, read_rects):
    path, _, grid, _ = build(tmp_path, [0, 1, 2])
    guides = [r for r in read_rects(path)
              if r[2] == pytest.approx(grid.pitch_x_mm, abs=TOL)
              and r[3] == pytest.approx(grid.pitch_y_mm, abs=TOL)]
    assert len(guides) == 3


def test_cut_guides_are_absent_when_switched_off(tmp_path, read_rects):
    path, _, grid, _ = build(tmp_path, [0, 1, 2], guides=False)
    guides = [r for r in read_rects(path)
              if r[2] == pytest.approx(grid.pitch_x_mm, abs=TOL)]
    assert guides == []


def test_every_page_carries_the_header(tmp_path):
    path, pages, *_ = build(tmp_path, range(0, 55))
    text = open(path, "rb").read().decode("latin-1")
    assert pages == 2
    assert text.count("PRINT AT 100%") == 2
    # page-of-total appears twice per page: once bold in the header, once in
    # the footer, so each page's marker shows up twice in the raw stream.
    assert text.count("page 1 of 2") == 2
    assert text.count("page 2 of 2") == 2


def test_title_appears_on_every_page(tmp_path):
    path, pages, *_ = build(tmp_path, range(0, 55), title="Calibration Sheet A")
    text = open(path, "rb").read().decode("latin-1")
    assert pages == 2
    assert text.count("Calibration Sheet A") == 2


def test_no_title_means_no_title_text(tmp_path):
    path, *_ = build(tmp_path, [0])
    text = open(path, "rb").read().decode("latin-1")
    assert "Calibration" not in text


def test_title_reserves_exactly_one_extra_line_of_header_space(tmp_path):
    _, _, plain_first, plain_other = build(tmp_path, [0])
    _, _, titled_first, titled_other = build(
        tmp_path, [0], title="Calibration Sheet A")
    assert plain_first.top_y_mm - titled_first.top_y_mm == pytest.approx(
        sheet.TITLE_LINE_MM, abs=TOL)
    assert plain_other.top_y_mm - titled_other.top_y_mm == pytest.approx(
        sheet.TITLE_LINE_MM, abs=TOL)


def test_labels_name_every_tag(tmp_path):
    path, *_ = build(tmp_path, [0, 7, 41])
    text = open(path, "rb").read().decode("latin-1")
    for tag_id in (0, 7, 41):
        assert f"36h11 #{tag_id}" in text


def test_labels_are_absent_when_switched_off(tmp_path):
    path, *_ = build(tmp_path, [0], label=False)
    assert "36h11 #0" not in open(path, "rb").read().decode("latin-1")


def test_page_media_box_matches_the_paper(tmp_path):
    path, *_ = build(tmp_path, [0])
    text = open(path, "rb").read().decode("latin-1")
    assert "/MediaBox [ 0 0 595 842 ]" in text  # A4 in whole points


def test_pdf_asks_viewers_not_to_scale_when_printing(tmp_path):
    path, *_ = build(tmp_path, [0])
    text = open(path, "rb").read().decode("latin-1")
    assert "/PrintScaling /None" in text
