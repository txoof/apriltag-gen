import pytest

from apriltag_gen.paper import page_size


def test_a4_is_210_by_297():
    assert page_size("a4") == (210.0, 297.0)


def test_letter_is_8_5_by_11_inches():
    width, height = page_size("letter")
    assert width == pytest.approx(8.5 * 25.4)
    assert height == pytest.approx(11 * 25.4)


def test_8_5x11_alias_resolves_to_letter():
    assert page_size("8.5x11") == page_size("LETTER")


def test_landscape_swaps_the_axes():
    assert page_size("a4", landscape=True) == (297.0, 210.0)


def test_a_series_halves_at_each_step():
    for smaller, larger in [("a5", "a4"), ("a4", "a3"), ("a3", "a2")]:
        small_area = page_size(smaller)[0] * page_size(smaller)[1]
        large_area = page_size(larger)[0] * page_size(larger)[1]
        assert large_area / small_area == pytest.approx(2.0, rel=0.01)


def test_unknown_paper_is_rejected():
    with pytest.raises(ValueError, match="unknown paper"):
        page_size("a9")
