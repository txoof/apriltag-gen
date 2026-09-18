import pytest

from apriltag_gen.units import MM_PER_INCH, mm_to_pt, parse_length


@pytest.mark.parametrize(
    "text,expected",
    [
        ("30", 30.0),
        ("30mm", 30.0),
        ("30 mm", 30.0),
        ("3cm", 30.0),
        ("1in", MM_PER_INCH),
        ('1.5"', 1.5 * MM_PER_INCH),
        ("2INCH", 2 * MM_PER_INCH),
        ("72pt", MM_PER_INCH),
    ],
)
def test_parse_length(text, expected):
    assert parse_length(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["", "mm", "-5", "0", "30 furlongs", "3..1mm"])
def test_parse_length_rejects_nonsense(text):
    with pytest.raises(ValueError):
        parse_length(text)


def test_mm_to_pt_is_exact_for_an_inch():
    assert mm_to_pt(MM_PER_INCH) == pytest.approx(72.0)
