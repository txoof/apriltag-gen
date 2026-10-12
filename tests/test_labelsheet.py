"""One tag per label: measured back out of the written PDF.

The fixture sheet T7161 has 18 labels of 63.5 x 46.57 mm (180 x 132 pt)
with 2.47 mm rounded corners, in 3 columns and 6 rows on A4.
"""

import pytest

from apriltag_gen import labelsheet, manifest, templates

TOL = 1e-3
CELLS = 8  # 36h11


@pytest.fixture
def t7161(label_templates):
    return templates.label_sheet("T7161")


def build(tmp_path, sheet, ids, tag_mm=30.0, **kwargs):
    path = tmp_path / "labels.pdf"
    pages, captions = labelsheet.build_label_pdf(
        path, "tag36h11", list(ids), tag_mm, tag_mm / CELLS, sheet, CELLS,
        **kwargs,
    )
    return path, pages, captions


def tag_bboxes(rects, tag_mm=30.0):
    """Group tag-cell rectangles into one bounding box per tag."""
    cell = tag_mm / CELLS
    boxes = [[x, y, x + w, y + h] for x, y, w, h in rects
             if h == pytest.approx(cell, abs=TOL)]

    def near(a, b):  # touching or within a cell: same tag
        return (a[0] <= b[2] + cell and b[0] <= a[2] + cell
                and a[1] <= b[3] + cell and b[1] <= a[3] + cell)

    merged = True
    while merged:
        merged = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                if near(boxes[i], boxes[j]):
                    a, b = boxes[i], boxes.pop(j)
                    boxes[i] = [min(a[0], b[0]), min(a[1], b[1]),
                                max(a[2], b[2]), max(a[3], b[3])]
                    merged = True
                    break
            if merged:
                break
    return sorted(boxes, key=lambda b: (-round(b[3], 3), b[0]))


def test_every_tag_measures_exactly_the_requested_size(tmp_path, t7161, read_rects):
    path, *_ = build(tmp_path, t7161, range(18))
    boxes = tag_bboxes(read_rects(path))
    assert len(boxes) == 18
    for left, bottom, right, top in boxes:
        assert right - left == pytest.approx(30.0, abs=TOL)
        assert top - bottom == pytest.approx(30.0, abs=TOL)


def test_tag_is_left_justified_inside_margin_and_quiet_zone(tmp_path, t7161, read_rects):
    path, *_ = build(tmp_path, t7161, [0])
    (left, *_), = tag_bboxes(read_rects(path))
    label_left, *_ = labelsheet.label_box(t7161, 0)
    assert left == pytest.approx(label_left + 2.0 + 30.0 / CELLS, abs=TOL)


def test_tag_is_vertically_centred_in_its_label(tmp_path, t7161, read_rects):
    path, *_ = build(tmp_path, t7161, [0])
    (_, bottom, _, top), = tag_bboxes(read_rects(path))
    _, label_bottom, _, label_h = labelsheet.label_box(t7161, 0)
    assert (bottom + top) / 2 == pytest.approx(label_bottom + label_h / 2, abs=TOL)


def test_quiet_zone_and_margin_stay_inside_every_label(tmp_path, t7161, read_rects):
    path, *_ = build(tmp_path, t7161, range(18))
    gap = 30.0 / CELLS
    for index, (left, bottom, right, top) in enumerate(tag_bboxes(read_rects(path))):
        lx, ly, lw, lh = labelsheet.label_box(t7161, index)
        assert left - gap >= lx + 2.0 - TOL
        assert bottom - gap >= ly + 2.0 - TOL
        assert right + gap <= lx + lw - 2.0 + TOL
        assert top + gap <= ly + lh - 2.0 + TOL


def test_first_label_is_top_left_of_the_page(t7161):
    left, bottom, width, height = labelsheet.label_box(t7161, 0)
    page_h = labelsheet.page_mm(t7161)[1]
    assert left == pytest.approx(21 * 25.4 / 72)
    assert bottom + height == pytest.approx(page_h - 25 * 25.4 / 72)


def test_small_tag_puts_caption_under(tmp_path, t7161):
    *_, captions = build(tmp_path, t7161, [0], tag_mm=25.0)
    assert captions == {"under"}


def test_tag_too_tall_for_a_caption_under_puts_it_right(tmp_path, t7161):
    *_, captions = build(tmp_path, t7161, [0], tag_mm=30.0)
    assert captions == {"right"}


def test_caption_under_stays_inside_the_safety_margin(t7161):
    spot = labelsheet.place(t7161, 0, 25.0, 25.0 / CELLS, 2.0, "36h11 #0")
    _, label_bottom, _, _ = labelsheet.label_box(t7161, 0)
    descent = labelsheet.CAPTION_PT * 25.4 / 72 * 0.25
    assert spot.caption == "under"
    assert spot.caption_y_mm - descent >= label_bottom + 2.0
    assert spot.caption_y_mm < spot.tag_y_mm - 25.0 / CELLS


def test_caption_with_no_room_anywhere_is_left_off(t7161):
    largest = labelsheet.max_tag_mm(t7161, 2.0, cells=CELLS)
    # A huge caption cannot fit right of the tag, and the tag fills the height.
    spot = labelsheet.place(t7161, 0, largest, largest / CELLS, 2.0, "W" * 60)
    assert spot.caption == "none"


def test_caption_text_is_drawn(tmp_path, t7161):
    path, *_ = build(tmp_path, t7161, [7])
    assert "36h11 #7" in open(path, "rb").read().decode("latin-1")


def test_no_labels_means_no_caption(tmp_path, t7161):
    path, _, captions = build(tmp_path, t7161, [7], label=False)
    assert captions == {"none"}
    assert "36h11 #7" not in open(path, "rb").read().decode("latin-1")


def test_too_big_a_tag_is_refused_with_the_largest_that_fits(tmp_path, t7161):
    with pytest.raises(ValueError, match=r"largest that fits is 34(\.\d)? mm"):
        build(tmp_path, t7161, [0], tag_mm=36.0)


def test_largest_reported_size_really_fits(tmp_path, t7161):
    largest = labelsheet.max_tag_mm(t7161, 2.0, cells=CELLS)
    build(tmp_path, t7161, [0], tag_mm=largest)


def test_margin_widens_to_clear_big_rounded_corners(t7161):
    from dataclasses import replace
    round_sheet = replace(t7161, round_mm=10.0)
    assert labelsheet.effective_margin_mm(round_sheet, 2.0) == pytest.approx(
        10.0 * (1 - 2 ** -0.5))
    assert labelsheet.effective_margin_mm(t7161, 2.0) == 2.0


def test_skip_starts_after_used_labels(t7161):
    pages = labelsheet.label_pages(list(range(20)), t7161, skip=5)
    assert pages[0][0] == (5, 0)
    assert len(pages[0]) == 13
    assert pages[1][0] == (0, 13)
    assert len(pages[1]) == 7


def test_skip_must_leave_a_label_free(t7161):
    with pytest.raises(ValueError, match="--skip"):
        labelsheet.label_pages([0], t7161, skip=18)


def test_ids_overflow_onto_more_sheets(tmp_path, t7161):
    _, pages, _ = build(tmp_path, t7161, range(40))
    assert pages == 3


def test_outlines_draw_one_rounded_box_per_label(tmp_path, t7161):
    plain, *_ = build(tmp_path, t7161, [0])
    plain_text = open(plain, "rb").read().decode("latin-1")
    outlined = tmp_path / "outlined.pdf"
    labelsheet.build_label_pdf(outlined, "tag36h11", [0], 30.0, 30.0 / CELLS,
                               t7161, CELLS, outlines=True)
    outlined_text = open(outlined, "rb").read().decode("latin-1")
    # roundRect is drawn as curves; each outline closes its path once more.
    assert outlined_text.count(" c\n") > plain_text.count(" c\n")
    assert outlined_text.count(" c\n") - plain_text.count(" c\n") == 18 * 4


def test_page_is_whole_point_a4_and_asks_viewers_not_to_scale(tmp_path, t7161):
    path, *_ = build(tmp_path, t7161, [0])
    text = open(path, "rb").read().decode("latin-1")
    assert "/MediaBox [ 0 0 595 842 ]" in text
    assert "/PrintScaling /None" in text


def test_manifest_matches_what_was_drawn(tmp_path, t7161, read_rects):
    path, *_ = build(tmp_path, t7161, range(4), skip=2)
    built = manifest.build_label_manifest("tag36h11", list(range(4)), 30.0,
                                          30.0 / CELLS, t7161, 2.0, skip=2)
    assert built["label_sheet"] == "T7161"
    drawn = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
             for b in tag_bboxes(read_rects(path))]
    listed = [(t["center_x_mm"], t["center_y_mm"]) for t in built["tags"]]
    assert len(drawn) == len(listed) == 4
    for got, want in zip(sorted(drawn), sorted(listed)):
        assert got == pytest.approx(want, abs=TOL)
