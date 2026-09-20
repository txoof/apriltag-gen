"""Manifest tests: read the rectangles the PDF actually drew and check the
exported positions match them, rather than trusting `tag_footprint`'s
arithmetic in isolation (same convention as `tests/test_sheet.py`).
"""

import pytest

from apriltag_gen import manifest, paper, sheet

TOL = 1e-3
A4 = paper.page_size("a4")
CELL = 30.0 / 8
GAP = CELL


def build(tmp_path, ids, **kwargs):
    options = dict(
        family="tag36h11", tag_mm=30.0, gap_mm=GAP, margin_mm=10.0,
        page_mm=A4, paper_name="a4",
    )
    options.update(kwargs)
    path = tmp_path / "sheet.pdf"
    pages, first, other = sheet.build_pdf(path, tag_ids=list(ids), **options)
    built = manifest.build_manifest(
        options["family"], list(ids), options["tag_mm"], options["gap_mm"],
        options["page_mm"], options["paper_name"], first, other,
    )
    return path, pages, first, other, built


def by_id(built):
    return {entry["id"]: entry for entry in built["tags"]}


def tag_cells(rects, tag_mm=30.0, cells=8):
    cell = tag_mm / cells
    return [r for r in rects if r[3] == pytest.approx(cell, abs=TOL)]


def bbox(rects):
    left = min(r[0] for r in rects)
    bottom = min(r[1] for r in rects)
    right = max(r[0] + r[2] for r in rects)
    top = max(r[1] + r[3] for r in rects)
    return left, bottom, right, top


def test_single_tag_centre_and_size_match_the_drawn_square(tmp_path, read_rects):
    path, _, _, _, built = build(tmp_path, [0])
    left, bottom, right, top = bbox(tag_cells(read_rects(path)))

    entry = by_id(built)[0]
    assert entry["size_mm"] == pytest.approx(30.0, abs=TOL)
    assert entry["center_x_mm"] == pytest.approx((left + right) / 2, abs=TOL)
    assert entry["center_y_mm"] == pytest.approx((bottom + top) / 2, abs=TOL)
    assert entry["page"] == 1


def test_two_tags_on_one_row_get_distinct_positions_matching_the_pdf(
    tmp_path, read_rects,
):
    path, _, grid, _, built = build(tmp_path, [0, 1])
    assert grid.columns >= 2
    cells = tag_cells(read_rects(path))

    # Split the drawn cells into "first column" / "second column" the same
    # way test_sheet.py's neighbour test does, independent of the manifest.
    boundary = grid.origin_x_mm + grid.pitch_x_mm
    first_cells = [c for c in cells if c[0] < boundary]
    second_cells = [c for c in cells if c[0] >= boundary]
    left0, bottom0, right0, top0 = bbox(first_cells)
    left1, bottom1, right1, top1 = bbox(second_cells)

    entries = by_id(built)
    assert entries[0]["center_x_mm"] == pytest.approx(
        (left0 + right0) / 2, abs=TOL)
    assert entries[0]["center_y_mm"] == pytest.approx(
        (bottom0 + top0) / 2, abs=TOL)
    assert entries[1]["center_x_mm"] == pytest.approx(
        (left1 + right1) / 2, abs=TOL)
    assert entries[1]["center_y_mm"] == pytest.approx(
        (bottom1 + top1) / 2, abs=TOL)
    # Same row, different column.
    assert entries[0]["center_y_mm"] == pytest.approx(
        entries[1]["center_y_mm"], abs=TOL)
    assert entries[1]["center_x_mm"] > entries[0]["center_x_mm"]


def test_every_tag_is_present_exactly_once_with_the_right_page(tmp_path):
    _, pages, first, other, built = build(tmp_path, range(0, 55))
    assert built["page_count"] == pages == 2

    entries = by_id(built)
    assert sorted(entries) == list(range(55))

    per_page = {1: 0, 2: 0}
    for entry in built["tags"]:
        per_page[entry["page"]] += 1
    assert per_page == {1: first.capacity, 2: 55 - first.capacity}


def test_page_two_position_matches_the_pdf_too(tmp_path, read_rects):
    """Page 2+ uses `other_grid`, a different top_y_mm than page 1 (no
    ruler block reserved) — check the manifest agrees with the PDF there
    too, not only on the page-1 cases above.
    """
    probe = sheet.plan_grid(A4, 30.0, GAP, 10.0, True,
                            sheet.HEADER_HEIGHT_MM + sheet.RULER_BLOCK_MM)
    overflow_id = probe.capacity  # first id that overflows onto page 2

    path, pages, first, other, built = build(
        tmp_path, range(0, overflow_id + 1),
    )
    assert pages == 2
    assert first.capacity == overflow_id

    cells = tag_cells(read_rects(path))
    page_two_cells = [c for c in cells if c[1] >= first.top_y_mm]
    left, bottom, right, top = bbox(page_two_cells)

    entry = by_id(built)[overflow_id]
    assert entry["page"] == 2
    assert entry["center_x_mm"] == pytest.approx((left + right) / 2, abs=TOL)
    assert entry["center_y_mm"] == pytest.approx((bottom + top) / 2, abs=TOL)
    assert entry["size_mm"] == pytest.approx(right - left, abs=TOL)


def test_manifest_size_reflects_the_requested_tag_size(tmp_path, read_rects):
    path, _, _, _, built = build(
        tmp_path, [0], tag_mm=25.4, gap_mm=25.4 / 8,
    )
    left, bottom, right, top = bbox(tag_cells(read_rects(path), tag_mm=25.4))
    entry = by_id(built)[0]
    assert entry["size_mm"] == pytest.approx(25.4, abs=TOL)
    assert right - left == pytest.approx(entry["size_mm"], abs=TOL)
    assert top - bottom == pytest.approx(entry["size_mm"], abs=TOL)


def test_write_manifest_round_trips_through_json(tmp_path):
    import json

    _, _, first, other, built = build(tmp_path, [0, 1, 2])
    path = tmp_path / "sheet.manifest.json"
    manifest.write_manifest(path, built)
    reloaded = json.loads(path.read_text())
    assert reloaded == built
