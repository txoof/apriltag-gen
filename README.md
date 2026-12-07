# apriltag-gen

Generates a print-ready PDF of AprilTags at a known physical size, with a
measuring scale on the first page so you can confirm the printer did not
rescale the sheet.

## Usage

```
uv run apriltag-gen                                  # 36h11, 30 mm, A4, one page from id 0
uv run apriltag-gen --start 0 --end 99               # ids 0..99 over as many pages as needed
uv run apriltag-gen -f 25h9 -s 1in -U -o tags.pdf    # 25h9 at 1 inch on 8.5x11
uv run apriltag-gen -A 3 --landscape                 # A3 landscape
uv run apriltag-gen --title "Corner Set A" --end 3   # title on every page,
                                                      # -> apriltags-36h11-30mm-a4-0-3-corner-set-a.pdf
uv run apriltag-gen --list-families
```

Defaults are 36h11, 30 mm, A4, starting at id 0, and enough tags to fill
one page.

| flag | meaning |
| --- | --- |
| `-f, --family` | `16h5`, `25h9`, `36h10`, `36h11` (the `tag` prefix is optional) |
| `-s, --size` | width of the black outer square: `30mm`, `1.5in`, `3cm`, `30` (bare = mm) |
| `--start`, `--end` | inclusive range of tag ids |
| `-p, --paper` | `a0`..`a6`, `letter`, `half-letter`, `legal`, `tabloid` |
| `-A N` | A-series shorthand, `-A 4` means A4 |
| `-U` | 8.5 x 11 inch (US Letter) |
| `--landscape` | rotate the page |
| `--margin`, `--gap` | page margin, and whitespace around each tag |
| `--no-labels`, `--no-cut-guides`, `--no-ruler` | drop the decorations |
| `-m, --manifest [PATH]` | also write a JSON manifest of each tag's real-world x/y/size in mm (default path: the output PDF's name with `.manifest.json`) |
| `-t, --title` | optional title printed at the top of every page, and slugified into the default output filename |
| `-o, --output` | output path (default derived from the options) |
| `-L, --label-sheet`, `--label-margin`, `--skip`, `--label-outlines` | one tag per label on an Avery sheet; see [Label sheets](#label-sheets) |

## Label sheets

`-L/--label-sheet PART` prints one tag per label on a die-cut Avery sheet:

```
uv run apriltag-gen -L L7161 -s 30mm                     # ids 0..17, one per label
uv run apriltag-gen -L L7161 -f 25h9 -s 20mm --start 40  # another series, another size
uv run apriltag-gen -L L7161 --skip 5 --end 9            # first 5 labels already used
uv run apriltag-gen -L L7161 --label-outlines            # test print on plain paper
uv run apriltag-gen --list-label-sheets
```

Each tag is left-justified and vertically centred in its label, with its
one-cell quiet zone and a 2 mm safety margin (`--label-margin`) inside the
label edge for paper-feed slop. The margin is widened automatically where a
label's rounded corners would otherwise clip it. The id caption goes under the
tag in small print if it fits inside the margin, otherwise to the right of
the tag; `--no-labels` drops it. A tag too big for the label is refused with
the largest size that fits (34.2 mm of 36h11 on L7161).

The page header, ruler and footer are not printed, since they would land on
labels. `--title` only names the output file. `--manifest` works as for plain
sheets and records the sheet in `label_sheet`.

Label layouts come from the [gLabels](https://github.com/j-evins/glabels-qt)
template database (about 300 rectangular Avery products, A4 and US Letter).
Its templates are GPL-3.0, so they are not shipped here: on first use they are
downloaded from a pinned gLabels commit, checked against SHA-256 digests, and
cached in `$XDG_CACHE_HOME/apriltag-gen/` (default `~/.cache/apriltag-gen/`).
The data is community-measured and can be a millimetre or so off Avery's own
figures, which is what the safety margin absorbs. An error there moves a tag
on its label but never changes its size.

## OpenSCAD export

`export-scad` decodes each tag's payload (border excluded, sized per family:
4x4 for 16h5, 5x5 for 25h9, 6x6 for 36h10/36h11) into a single family-scoped
OpenSCAD array, `TAG_<FAMILY>_BITS`, indexed directly by tag id, so a
consuming module can look up `TAG_36H11_BITS[id]` with no name-by-construction
lookup and no `search()`:

```
uv run apriltag-gen export-scad --start 450 --end 451
# -> apriltags-36h11-450-451.scad
uv run apriltag-gen export-scad -f 25h9 --start 0 --end 0 -o tag0.scad
```

It takes the same tag range flags as `generate` (`-f/--family`, `--start`,
`--end`) plus `-o/--output`; `--end` defaults to `--start` if omitted. The
array always runs from index 0 to `--end`; any id below `--start` is a `[]`
placeholder so the real ids' indices still line up. Each tag's entry is 0/1
ints, `1` = white cell, `0` = black cell:

```scad
TAG_36H11_BITS = [
  [], // id 0 -- below --start, left empty
  ...
  [[1,1,0,0,1,1], [1,0,1,0,1,0], [0,1,0,0,1,1], [0,0,0,0,1,0], [1,0,1,1,1,1], [1,1,0,1,1,0]], // id 450
  [[1,0,0,1,0,1], [0,1,0,1,0,1], [0,0,0,0,1,0], [1,1,1,1,1,0], [0,1,1,1,0,0], [0,0,0,1,1,0]], // id 451
];
```

## What "30 mm" measures

The **black outer square**, not the white margin around it. That is the
dimension AprilTag detectors mean by `tag_size`, so the number you asked for
here is the number you feed the detector.

```
   +---------------+
   |  #########    |   <- white quiet zone, one cell wide, added outside
   |  #.#..##.#    |
   |  #..#.#..#    |
   |  #########    |
   +---------------+
      |<- 30mm ->|      black outer square
```

`--gap` defaults to one tag cell (3.75 mm for a 30 mm 36h11 tag), which is the
quiet zone the detector expects. Neighbouring tags are therefore two gaps
apart. Raising it costs tags per page; lowering it below one cell risks
detection failures.

## Position manifest

`--manifest` writes a JSON file alongside the PDF with every tag's real-world
position, so a consumer doesn't need to reverse-engineer the PDF to find out
where a tag actually landed:

```json
{
  "family": "tag36h11",
  "tag_mm": 30.0,
  "paper": "a4",
  "page_mm": [210.0, 297.0],
  "page_count": 1,
  "origin": "page bottom-left corner, millimetres, y up (PDF convention); ...",
  "tags": [
    {"id": 0, "page": 1, "center_x_mm": 30.0, "center_y_mm": 224.25, "size_mm": 30.0}
  ]
}
```

Position is each tag's black-square **centre**, in millimetres, with (0, 0)
at the page's bottom-left corner and y increasing upward — the same frame
`sheet.py` draws in. `size_mm` is the nominal design size, not a measured
one; check it against a real ruler on page 1 before trusting it.

## Examples

`examples/` has real output from the commands above:

| file | from |
| --- | --- |
| `apriltags-36h11-30mm-a4-0-3-corner-set-a.pdf` (+ `.manifest.json`) | `apriltag-gen --title "Corner Set A" --end 3 --manifest` |
| `apriltags-25h9-25.4mm-letter-0-1-bench-test.pdf` | `apriltag-gen -f 25h9 -s 1in -U --title "Bench Test" --end 1` |

## Printing

Print at 100% / actual size. Turn off "fit to page", "shrink oversized pages"
and "scale to paper" — every one of them silently changes the tag size. Then
put a ruler on page 1: if the scale reads true in both mm and inches, the tags
are the size the header claims.

## Tests

```
uv run pytest -q
```

The geometry tests read the rectangles back out of the generated PDF and
assert the printed sizes to within a micron, rather than trusting the layout
arithmetic. `tests/test_tags.py` pins 36h11 id 0 against the published
codeword `0xd5d628584` so an upstream change cannot alter what gets printed.

## License

MIT. See LICENSE.
