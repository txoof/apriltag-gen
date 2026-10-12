import json
import re

import pytest

from apriltag_gen import cli, tags


def _read_family_bits(path, var_name="TAG_36H11_BITS"):
    match = re.search(rf"{re.escape(var_name)} = (\[[\s\S]*?\]);", path.read_text())
    assert match
    return json.loads(re.sub(r"//[^\n]*", "", match.group(1)))


def run(tmp_path, *args, name="out.pdf"):
    path = tmp_path / name
    code = cli.main([*args, "-o", str(path)])
    return code, path


def test_defaults_are_36h11_at_30mm_on_a4(tmp_path, capsys, read_rects):
    code, path = run(tmp_path)
    assert code == 0
    out = capsys.readouterr().out
    assert "tag36h11" in out and "30 mm" in out and "a4" in out
    assert "1 a4 page" in out
    cells = [r for r in read_rects(path) if r[3] == pytest.approx(30 / 8, abs=1e-3)]
    left = min(r[0] for r in cells)
    right = max(r[0] + r[2] for r in cells)
    # Five columns of 30 mm tags with a 3.75 mm quiet zone either side.
    assert right - left == pytest.approx(5 * 37.5 - 2 * 3.75, abs=1e-3)


def test_default_end_fills_exactly_one_page(tmp_path, capsys):
    code, _ = run(tmp_path)
    assert code == 0
    assert "25 tags (0..24)" in capsys.readouterr().out


def test_default_end_respects_start(tmp_path, capsys):
    run(tmp_path, "--start", "100")
    assert "25 tags (100..124)" in capsys.readouterr().out


def test_range_spans_pages(tmp_path, capsys):
    run(tmp_path, "--start", "0", "--end", "99")
    out = capsys.readouterr().out
    assert "100 tags (0..99)" in out
    assert "on 4 a4 page(s)" in out  # 25 + 30 + 30 + 15


def test_us_letter_switch(tmp_path, capsys):
    run(tmp_path, "-U")
    assert "letter" in capsys.readouterr().out


def test_a_series_switch(tmp_path, capsys):
    run(tmp_path, "-A", "3")
    out = capsys.readouterr().out
    assert "a3" in out
    assert "7x9=63" in out  # A3 continuation page, ~2x the A4 grid


def test_letter_holds_fewer_than_a4_at_the_same_size(tmp_path, capsys):
    run(tmp_path, "-U", "--end", "5")
    letter = capsys.readouterr().out
    run(tmp_path, "--end", "5")
    a4 = capsys.readouterr().out
    assert "5x5=25" in letter          # 279.4 mm tall
    assert "5x6=30" in a4              # 297 mm tall


def test_inch_size(tmp_path, capsys, read_rects):
    _, path = run(tmp_path, "-s", "1in", "--end", "0")
    assert "25.4 mm" in capsys.readouterr().out
    cells = [r for r in read_rects(path)
             if r[3] == pytest.approx(25.4 / 8, abs=1e-3)]
    width = max(r[0] + r[2] for r in cells) - min(r[0] for r in cells)
    assert width == pytest.approx(25.4, abs=1e-3)


def test_landscape_swaps_the_grid(tmp_path, capsys):
    run(tmp_path, "--landscape", "--end", "0")
    assert "7x4=28" in capsys.readouterr().out


def test_family_without_the_tag_prefix(tmp_path, capsys):
    run(tmp_path, "-f", "25h9", "--end", "0")
    assert "tag25h9" in capsys.readouterr().out


def test_bare_help_points_to_subcommand_help(capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--help"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "export-scad" in out
    assert "generate --help" in out and "export-scad --help" in out


def test_list_families(capsys):
    assert cli.main(["--list-families"]) == 0
    out = capsys.readouterr().out
    assert "36h11    ids 0..586" in out
    assert "16h5     ids 0..29" in out


@pytest.mark.parametrize(
    "args,message",
    [
        (["-f", "41h12"], "unknown family"),
        (["-s", "banana"], "cannot read"),
        (["-p", "a9"], "unknown paper"),
        (["--start", "5", "--end", "1"], "must not be less than"),
        (["--end", "9999"], "exceeds the last"),
        (["--start", "-1"], "must be within"),
        (["-s", "400mm"], "no tags fit"),
    ],
)
def test_bad_input_exits_with_2_and_says_why(tmp_path, capsys, args, message):
    code, _ = run(tmp_path, *args)
    assert code == 2
    assert message in capsys.readouterr().err


def test_paper_switches_are_mutually_exclusive(tmp_path):
    with pytest.raises(SystemExit):
        run(tmp_path, "-U", "-A", "4")


def test_default_filename_describes_the_sheet(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--end", "2"]) == 0
    assert (tmp_path / "apriltags-36h11-30mm-a4-0-2.pdf").exists()


def test_manifest_flag_with_no_path_derives_one_from_the_output(tmp_path):
    import json

    code, path = run(tmp_path, "--end", "2")
    assert code == 0
    code, path = run(tmp_path, "--end", "2", "--manifest")
    assert code == 0
    manifest_path = path.with_suffix(".manifest.json")
    assert manifest_path.exists()
    data = json.loads(manifest_path.read_text())
    assert sorted(t["id"] for t in data["tags"]) == [0, 1, 2]


def test_title_is_slugified_into_the_default_filename(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--end", "2", "--title", "Corner Set A (rev. 2)!"]) == 0
    assert (tmp_path
            / "apriltags-36h11-30mm-a4-0-2-corner-set-a-rev-2.pdf").exists()


def test_title_does_not_affect_an_explicit_output_path(tmp_path):
    code, path = run(tmp_path, "--end", "2", "--title", "Corner Set A")
    assert code == 0
    assert path.exists()  # explicit -o from the run() helper, no slug appended


def test_title_appears_in_the_generated_pdf(tmp_path):
    _, path = run(tmp_path, "--end", "2", "--title", "Corner Set A")
    assert "Corner Set A" in open(path, "rb").read().decode("latin-1")


def test_blank_title_is_ignored(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--end", "2", "--title", "   "]) == 0
    assert (tmp_path / "apriltags-36h11-30mm-a4-0-2.pdf").exists()


def test_export_scad_decodes_id_0_against_the_published_codeword(tmp_path):
    # Same 0xd5d628584 codeword pinned in tests/test_tags.py, so both the
    # PDF decode path and the OpenSCAD export path are checked against it.
    bits = format(0xD5D628584, "036b")
    expected = [
        [int(bit) for bit in bits[row * 6:(row + 1) * 6]]
        for row in range(6)
    ]

    output = tmp_path / "tag0.scad"
    code = cli.main(["export-scad", "--end", "0", "-o", str(output)])
    assert code == 0

    array = _read_family_bits(output)
    assert array[0] == expected


def test_export_scad_unwritable_output_exits_with_2_and_says_why(tmp_path, capsys):
    code = cli.main(["export-scad", "--end", "0", "-o", str(tmp_path / "missing" / "out.scad")])
    assert code == 2
    assert "cannot write" in capsys.readouterr().err


def test_export_scad_default_filename_follows_the_range_naming_pattern(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["export-scad", "--start", "450", "--end", "451"]) == 0
    assert (tmp_path / "apriltags-36h11-450-451.scad").exists()


def test_export_scad_is_a_single_array_indexed_from_zero(tmp_path):
    output = tmp_path / "tags.scad"
    code = cli.main(["export-scad", "--start", "450", "--end", "451", "-o", str(output)])
    assert code == 0

    array = _read_family_bits(output)
    assert len(array) == 452
    assert array[:450] == [[]] * 450
    assert array[450] == [list(row) for row in tags.payload_bits("36h11", 450)]
    assert array[451] == [list(row) for row in tags.payload_bits("36h11", 451)]


def test_export_scad_variable_name_and_payload_shape_follow_family(tmp_path):
    output = tmp_path / "tags.scad"
    code = cli.main(["export-scad", "-f", "25h9", "--end", "0", "-o", str(output)])
    assert code == 0

    array = _read_family_bits(output, var_name="TAG_25H9_BITS")
    expected = [list(row) for row in tags.payload_bits("25h9", 0)]
    assert len(expected) == 5 and len(expected[0]) == 5  # 25h9's own 5x5 payload
    assert array == [expected]


def test_manifest_flag_with_explicit_path(tmp_path):
    import json

    manifest_path = tmp_path / "positions.json"
    code, _ = run(tmp_path, "--end", "2", "--manifest", str(manifest_path))
    assert code == 0
    assert manifest_path.exists()
    data = json.loads(manifest_path.read_text())
    assert len(data["tags"]) == 3


def test_label_sheet_fills_one_sheet_by_default(tmp_path, capsys, label_templates):
    code, path = run(tmp_path, "-L", "T7161")
    assert code == 0 and path.exists()
    out = capsys.readouterr().out
    assert "18 tags (0..17)" in out and "1 T7161 sheet" in out


def test_label_sheet_default_end_leaves_out_skipped_labels(tmp_path, capsys,
                                                           label_templates):
    run(tmp_path, "-L", "T7161", "--start", "100", "--skip", "5")
    out = capsys.readouterr().out
    assert "13 tags (100..112)" in out and "5 skipped" in out


def test_label_sheet_reports_where_the_caption_went(tmp_path, capsys,
                                                    label_templates):
    run(tmp_path, "-L", "T7161", "-s", "25mm")
    assert "caption under the tag" in capsys.readouterr().out


def test_label_sheet_refuses_an_explicit_paper(tmp_path, capsys, label_templates):
    code, _ = run(tmp_path, "-L", "T7161", "-p", "a4")
    assert code == 2
    assert "sets the paper" in capsys.readouterr().err


def test_label_sheet_refuses_a_tag_that_does_not_fit(tmp_path, capsys,
                                                     label_templates):
    code, _ = run(tmp_path, "-L", "T7161", "-s", "40mm")
    assert code == 2
    assert "largest that fits" in capsys.readouterr().err


def test_label_sheet_refuses_too_large_a_skip(tmp_path, capsys, label_templates):
    code, _ = run(tmp_path, "-L", "T7161", "--skip", "18")
    assert code == 2
    assert "--skip must be within 0..17" in capsys.readouterr().err


def test_label_sheet_unknown_part(tmp_path, capsys, label_templates):
    code, _ = run(tmp_path, "-L", "NOPE")
    assert code == 2
    assert "unknown Avery label sheet" in capsys.readouterr().err


def test_label_sheet_default_filename_names_the_part(tmp_path, monkeypatch,
                                                     label_templates):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["-L", "T7161", "--end", "2"]) == 0
    assert (tmp_path / "apriltags-36h11-30mm-t7161-0-2.pdf").exists()


def test_label_sheet_manifest_names_the_sheet(tmp_path, label_templates):
    code, path = run(tmp_path, "-L", "T7161", "--end", "2", "-m")
    assert code == 0
    built = json.loads(path.with_suffix(".manifest.json").read_text())
    assert built["label_sheet"] == "T7161" and len(built["tags"]) == 3


def test_list_label_sheets(capsys, label_templates):
    assert cli.main(["--list-label-sheets"]) == 0
    out = capsys.readouterr().out
    assert "T7161" in out and "TROUND" not in out
