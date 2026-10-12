"""gLabels template loading, against the hand-written fixture in tests/data."""

import hashlib

import pytest

from apriltag_gen import templates

PT = 25.4 / 72


def test_bare_lengths_are_points_and_suffixes_are_honoured():
    assert templates._length_mm("72") == pytest.approx(25.4)
    assert templates._length_mm("9pt") == pytest.approx(9 * PT)
    assert templates._length_mm("63.5mm") == pytest.approx(63.5)
    assert templates._length_mm("2.625in") == pytest.approx(2.625 * 25.4)


def test_unreadable_length_is_rejected():
    with pytest.raises(ValueError, match="gLabels length"):
        templates._length_mm("wide")


def test_sheet_dimensions_are_read_in_millimetres(label_templates):
    sheet = templates.label_sheet("T7161")
    assert sheet.label_w_mm == pytest.approx(180 * PT)
    assert sheet.label_h_mm == pytest.approx(132 * PT)
    assert sheet.round_mm == pytest.approx(7 * PT)
    assert sheet.capacity == 18
    assert sheet.origins_mm[0] == pytest.approx((21 * PT, 25 * PT))
    assert sheet.origins_mm[1] == pytest.approx(((21 + 187) * PT, 25 * PT))


def test_a4_template_gets_the_whole_point_page_preview_prints_at_100(label_templates):
    sheet = templates.label_sheet("T7161")
    assert sheet.paper_name == "a4"
    assert sheet.page_pt == (595, 842)


def test_us_letter_template_maps_to_letter(label_templates):
    sheet = templates.label_sheet("T5000")
    assert sheet.paper_name == "letter"
    assert sheet.page_pt == (612, 792)
    assert sheet.label_w_mm == pytest.approx(4 * 25.4)


def test_equiv_links_are_followed_through_more_than_one_hop(label_templates):
    direct = templates.label_sheet("T7161")
    via = templates.label_sheet("J-T7161")
    assert via.part == "J-T7161"
    assert via.origins_mm == direct.origins_mm


def test_part_lookup_ignores_case_and_an_avery_prefix(label_templates):
    assert templates.label_sheet("avery t7161").capacity == 18
    assert templates.label_sheet("Avery-T7161").capacity == 18


def test_labels_are_in_reading_order_across_layouts(label_templates):
    sheet = templates.label_sheet("T2LAY")
    tops = [top for _, top in sheet.origins_mm]
    assert tops == sorted(tops)
    assert sheet.origins_mm[0] == pytest.approx((10.0, 20.0))
    assert sheet.origins_mm[1] == pytest.approx((110.0, 20.0))


def test_round_labels_are_refused(label_templates):
    with pytest.raises(ValueError, match="only rectangular"):
        templates.label_sheet("TROUND")


def test_other_brands_are_not_offered_as_avery(label_templates):
    with pytest.raises(ValueError, match="unknown Avery"):
        templates.label_sheet("T9999")


def test_unknown_part_is_rejected(label_templates):
    with pytest.raises(ValueError, match="unknown Avery"):
        templates.label_sheet("NOPE")


def test_listing_skips_sheets_that_cannot_be_laid_out(label_templates):
    parts = {s.part for s in templates.list_label_sheets()}
    assert {"T7161", "L-T7161", "J-T7161", "T5000", "T2LAY"} <= parts
    assert "TROUND" not in parts and "T9999" not in parts


class _Response:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_download_is_cached_and_reused(tmp_path, monkeypatch):
    data = b"<Glabels-templates/>"
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        return _Response(data)

    monkeypatch.setattr(templates.urllib.request, "urlopen", fake_urlopen)
    digest = hashlib.sha256(data).hexdigest()
    first = templates._fetch("x.xml", digest, tmp_path)
    second = templates._fetch("x.xml", digest, tmp_path)
    assert first == second and first.read_bytes() == data
    assert len(calls) == 1
    assert templates.GLABELS_COMMIT in calls[0]


def test_download_with_the_wrong_checksum_is_refused_and_not_cached(
        tmp_path, monkeypatch):
    monkeypatch.setattr(templates.urllib.request, "urlopen",
                        lambda url, timeout: _Response(b"tampered"))
    with pytest.raises(ValueError, match="checksum"):
        templates._fetch("x.xml", "0" * 64, tmp_path)
    assert not (tmp_path / "x.xml").exists()


def test_download_failure_says_what_was_being_fetched(tmp_path, monkeypatch):
    def offline(url, timeout):
        raise OSError("network is unreachable")

    monkeypatch.setattr(templates.urllib.request, "urlopen", offline)
    with pytest.raises(ValueError, match="cannot download label templates"):
        templates._fetch("x.xml", "0" * 64, tmp_path)


def test_cache_follows_xdg_cache_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert templates.cache_dir().is_relative_to(tmp_path)
