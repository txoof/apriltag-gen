import pytest

from apriltag_gen.paper import SIZES, page_size, page_size_pt


def test_a4_is_210_by_297_to_within_a_fifth_of_a_millimetre():
    width, height = page_size("a4")
    assert width == pytest.approx(210.0, abs=0.2)
    assert height == pytest.approx(297.0, abs=0.2)


def test_a4_is_the_whole_point_size_macos_preview_matches():
    # 595.2756 x 841.8898 (exact mm) makes Preview default to Scale to Fit.
    assert page_size_pt("a4") == (595, 842)


def test_every_paper_is_whole_points():
    for name in SIZES:
        assert all(isinstance(v, int) for v in page_size_pt(name)), name


def test_every_a_size_is_within_a_point_of_its_iso_millimetres():
    iso = {"a0": (841, 1189), "a1": (594, 841), "a2": (420, 594),
           "a3": (297, 420), "a4": (210, 297), "a5": (148, 210),
           "a6": (105, 148)}
    for name, mm in iso.items():
        for got, want in zip(page_size_pt(name), mm):
            assert got == pytest.approx(want * 72 / 25.4, abs=1.0), name


def test_letter_is_8_5_by_11_inches():
    width, height = page_size("letter")
    assert width == pytest.approx(8.5 * 25.4)
    assert height == pytest.approx(11 * 25.4)


def test_8_5x11_alias_resolves_to_letter():
    assert page_size("8.5x11") == page_size("LETTER")


def test_landscape_swaps_the_axes():
    assert page_size_pt("a4", landscape=True) == (842, 595)
    assert page_size("a4", landscape=True) == page_size("a4")[::-1]


def test_a_series_halves_at_each_step():
    for smaller, larger in [("a5", "a4"), ("a4", "a3"), ("a3", "a2")]:
        small_area = page_size(smaller)[0] * page_size(smaller)[1]
        large_area = page_size(larger)[0] * page_size(larger)[1]
        assert large_area / small_area == pytest.approx(2.0, rel=0.01)


def test_unknown_paper_is_rejected():
    with pytest.raises(ValueError, match="unknown paper"):
        page_size("a9")
