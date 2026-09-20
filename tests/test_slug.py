from apriltag_gen.slug import slugify


def test_lowercases_and_hyphenates_spaces():
    assert slugify("Calibration Sheet") == "calibration-sheet"


def test_strips_punctuation():
    assert slugify("Corner Set A (rev. 2)!") == "corner-set-a-rev-2"


def test_collapses_runs_of_separators():
    assert slugify("too   many---spaces") == "too-many-spaces"


def test_strips_leading_and_trailing_separators():
    assert slugify("  -- edge case -- ") == "edge-case"


def test_numbers_survive():
    assert slugify("Batch 300-449") == "batch-300-449"


def test_empty_or_symbols_only_yields_empty_string():
    assert slugify("   ") == ""
    assert slugify("!!!") == ""
