import pytest

from apriltag_gen import tags

# tag36h11 id 0 is codeword 0xd5d628584: 36 bits, 1 = white, laid out row-wise
# into the 6x6 payload, wrapped in a one-cell black border. Written out here so
# a change in the upstream generator cannot silently alter what we print.
TAG36H11_ID0 = (
    "########",
    "#..#.#.#",
    "##...#.#",
    "##..####",
    "#.#.####",
    "##.#..##",
    "####.###",
    "########",
)


def test_family_names_accept_both_spellings():
    assert tags.normalise_family("36h11") == "tag36h11"
    assert tags.normalise_family("tag36h11") == "tag36h11"


def test_unknown_family_is_rejected():
    with pytest.raises(ValueError, match="unknown family"):
        tags.normalise_family("41h12")


def test_36h11_id0_matches_the_published_codeword():
    assert tags.tag_bits("36h11", 0) == TAG36H11_ID0


def test_payload_bits_agree_with_the_raw_code():
    """Independently re-derive the payload from 0xd5d628584."""
    bits = format(0xD5D628584, "036b")
    expected = [
        "".join("." if bit == "1" else "#" for bit in bits[row * 6:(row + 1) * 6])
        for row in range(6)
    ]
    rendered = [row[1:-1] for row in tags.tag_bits("36h11", 0)[1:-1]]
    assert rendered == expected


@pytest.mark.parametrize(
    "family,cells", [("16h5", 6), ("25h9", 7), ("36h10", 8), ("36h11", 8)]
)
def test_tag_is_square_with_a_solid_black_border(family, cells):
    rows = tags.tag_bits(family, 1)
    assert len(rows) == cells
    assert all(len(row) == cells for row in rows)
    assert rows[0] == "#" * cells
    assert rows[-1] == "#" * cells
    assert all(row[0] == "#" and row[-1] == "#" for row in rows)


def test_id_range_is_enforced():
    assert tags.max_id("36h11") == 586
    with pytest.raises(ValueError, match="out of range"):
        tags.tag_bits("36h11", 587)


def test_black_runs_cover_every_black_cell_exactly_once():
    rows = tags.tag_bits("36h11", 42)
    covered = set()
    for y, start, length in tags.black_runs(rows):
        for x in range(start, start + length):
            assert (y, x) not in covered
            covered.add((y, x))
    expected = {
        (y, x)
        for y, row in enumerate(rows)
        for x, cell in enumerate(row)
        if cell == "#"
    }
    assert covered == expected


def test_payload_bits_matches_the_published_codeword():
    bits = format(0xD5D628584, "036b")
    expected = tuple(
        tuple(int(bit) for bit in bits[row * 6:(row + 1) * 6])
        for row in range(6)
    )
    assert tags.payload_bits("36h11", 0) == expected


def test_black_runs_are_merged_not_per_cell():
    rows = tags.tag_bits("36h11", 0)
    runs = list(tags.black_runs(rows))
    black_cells = sum(row.count("#") for row in rows)
    assert len(runs) < black_cells
