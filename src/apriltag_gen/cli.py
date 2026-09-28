"""Command line entry point."""

import argparse
import json
import sys
from pathlib import Path

from . import manifest as manifest_mod
from . import paper, sheet, tags
from .slug import slugify
from .units import parse_length

DEFAULT_FAMILY = "36h11"
DEFAULT_SIZE = "30mm"
DEFAULT_PAPER = "a4"
DEFAULT_MARGIN = "10mm"

_COMMANDS = ("generate", "export-scad")


def _add_range_args(parser, end_help):
    parser.add_argument(
        "-f", "--family", default=DEFAULT_FAMILY,
        help=f"tag family, e.g. 36h11 or tag36h11 (default: {DEFAULT_FAMILY})",
    )
    parser.add_argument("--start", type=int, default=0,
                        help="first tag id (default: 0)")
    parser.add_argument("--end", type=int, default=None, help=end_help)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="apriltag-gen",
        description=(
            "Generate a print-ready PDF of true-to-size AprilTags, or export "
            "their payload bits for OpenSCAD. Bare options with no subcommand "
            "name default to 'generate', so old invocations keep working -- "
            "but that also means this top-level --help cannot show either "
            "subcommand's own flags. Run 'apriltag-gen generate --help' or "
            "'apriltag-gen export-scad --help' for those."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  apriltag-gen                          "
            "36h11, 30 mm, A4, one page from id 0\n"
            "  apriltag-gen --start 0 --end 99       "
            "ids 0 to 99 over as many pages as needed\n"
            "  apriltag-gen -f 25h9 -s 1in -p letter -o tags.pdf\n"
            "  apriltag-gen export-scad --start 450 --end 451\n"
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser(
        _COMMANDS[0], help="Generate a print-ready PDF sheet of tags (default)",
    )
    _build_generate_parser(generate)

    export_scad = subparsers.add_parser(
        _COMMANDS[1],
        help="Export decoded tag payload bits as an OpenSCAD file",
    )
    _add_range_args(
        export_scad,
        end_help="last tag id, inclusive (default: same as --start)",
    )
    export_scad.add_argument(
        "-o", "--output", default=None,
        help="output .scad path (default: derived from family and id range)",
    )

    return parser


def _build_generate_parser(parser):
    _add_range_args(
        parser,
        end_help="last tag id, inclusive (default: however many fill one page)",
    )
    parser.add_argument(
        "-s", "--size", default=DEFAULT_SIZE,
        help="width of the black outer square, e.g. 30mm, 1.5in "
             f"(default: {DEFAULT_SIZE}); a bare number is millimetres",
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "-p", "--paper", default=None,
        help=f"paper size: {', '.join(sorted(paper.SIZES))} "
             f"(default: {DEFAULT_PAPER})",
    )
    group.add_argument(
        "-A", "--a-series", dest="a_series", metavar="N", default=None,
        help="A-series shorthand: -A 4 means A4",
    )
    group.add_argument(
        "-U", "--us-letter", dest="us_letter", action="store_true",
        help="8.5 x 11 inch (US Letter)",
    )

    parser.add_argument("--landscape", action="store_true",
                        help="rotate the page to landscape")
    parser.add_argument(
        "--margin", default=DEFAULT_MARGIN,
        help=f"page margin (default: {DEFAULT_MARGIN})",
    )
    parser.add_argument(
        "--gap", default=None,
        help="white space around each tag (default: one tag cell, which is "
             "the quiet zone AprilTag detection expects)",
    )
    parser.add_argument(
        "-t", "--title", default=None,
        help="optional title printed at the top of every page; also "
             "slugified into the default output filename",
    )
    parser.add_argument("-o", "--output", default=None,
                        help="output PDF path (default: derived from options)")
    parser.add_argument(
        "-m", "--manifest", nargs="?", const=True, default=None,
        help="also write a JSON position manifest (each tag's real-world "
             "x/y/size in mm); with no path, derived from the output PDF's "
             "name",
    )
    parser.add_argument("--no-labels", dest="labels", action="store_false",
                        help="omit the id caption under each tag")
    parser.add_argument("--no-cut-guides", dest="guides", action="store_false",
                        help="omit the faint cutting guides")
    parser.add_argument("--no-ruler", dest="ruler", action="store_false",
                        help="omit the measuring scale on page 1")
    parser.add_argument("--list-families", action="store_true",
                        help="print the families and their id ranges, then exit")
    return parser


def _check_start(family, start, highest):
    """Shared by both subcommands so a wording change can't drift between them."""
    if start < 0 or start > highest:
        raise ValueError(f"--start must be within 0..{highest} for {family}")


def _check_end(family, start, end, highest):
    if end < start:
        raise ValueError("--end must not be less than --start")
    if end > highest:
        raise ValueError(f"--end {end} exceeds the last {family} id ({highest})")


def resolve_paper(args):
    if args.a_series is not None:
        return f"a{str(args.a_series).lower().removeprefix('a')}"
    if args.us_letter:
        return "letter"
    return args.paper or DEFAULT_PAPER


def default_output(family, tag_mm, paper_name, first, last, title=None):
    stem = (
        f"apriltags-{family.removeprefix('tag')}-{tag_mm:g}mm-"
        f"{paper_name}-{first}-{last}"
    )
    slug = slugify(title) if title else ""
    if slug:
        stem = f"{stem}-{slug}"
    return Path(f"{stem}.pdf")


def default_scad_output(family, first, last):
    return Path(f"apriltags-{family.removeprefix('tag')}-{first}-{last}.scad")


def _format_bit_matrix(rows):
    return "[" + ", ".join(
        json.dumps(row, separators=(",", ":")) for row in rows
    ) + "]"


def _family_bits_var(family):
    return f"TAG_{family.removeprefix('tag').upper()}_BITS"


def _format_family_bits(family, start, end):
    """A single array indexed by id, 0..end, so a consumer can index it
    directly with no lookup-by-name and no search() for ids below --start.
    """
    name = _family_bits_var(family)
    lines = [f"{name} = ["]
    for tag_id in range(end + 1):
        entry = (
            "[]" if tag_id < start else _format_bit_matrix(tags.payload_bits(family, tag_id))
        )
        suffix = "," if tag_id < end else ""
        lines.append(f"  {entry}{suffix} // id {tag_id}")
    lines.append("];")
    return "\n".join(lines)


def _normalise_argv(argv):
    """Let bare options mean `generate ...`, so the old flat CLI still works."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and (argv[0] in _COMMANDS or argv[0] in ("-h", "--help")):
        return argv
    return ["generate", *argv]


def main(argv=None):
    args = build_parser().parse_args(_normalise_argv(argv))

    if args.command == "export-scad":
        return run_export_scad(args)
    return run_generate(args)


def run_export_scad(args):
    try:
        family = tags.normalise_family(args.family)
        highest = tags.max_id(family)
        _check_start(family, args.start, highest)
        end = args.start if args.end is None else args.end
        _check_end(family, args.start, end, highest)
    except ValueError as error:
        print(f"apriltag-gen: {error}", file=sys.stderr)
        return 2

    tag_ids = list(range(args.start, end + 1))
    output = Path(args.output) if args.output else default_scad_output(
        family, args.start, end
    )

    try:
        output.write_text(_format_family_bits(family, args.start, end) + "\n")
    except OSError as error:
        print(f"apriltag-gen: cannot write {output}: {error}", file=sys.stderr)
        return 2

    print(f"{output}: {len(tag_ids)} tags ({args.start}..{end}) of {family}")
    return 0


def run_generate(args):
    if args.list_families:
        for name in tags.FAMILIES:
            print(f"{name.removeprefix('tag'):8s} ids 0..{tags.max_id(name)}")
        return 0

    try:
        family = tags.normalise_family(args.family)
        tag_mm = parse_length(args.size)
        margin_mm = parse_length(args.margin)
        paper_name = resolve_paper(args)
        page_mm = paper.page_size(paper_name, landscape=args.landscape)
        highest = tags.max_id(family)
        _check_start(family, args.start, highest)
    except ValueError as error:
        print(f"apriltag-gen: {error}", file=sys.stderr)
        return 2

    title = args.title.strip() if args.title else None
    title = title or None

    cells = len(tags.tag_bits(family, 0))
    gap_mm = parse_length(args.gap) if args.gap else tag_mm / cells

    if args.end is None:
        reserved = sheet.header_reserved_mm(title) + (
            sheet.RULER_BLOCK_MM if args.ruler else 0.0
        )
        grid = sheet.plan_grid(page_mm, tag_mm, gap_mm, margin_mm,
                               args.labels, reserved)
        if grid.capacity < 1:
            print("apriltag-gen: no tags fit — reduce --size or --margin, "
                  "or use larger paper", file=sys.stderr)
            return 2
        end = args.start + grid.capacity - 1
    else:
        end = args.end

    try:
        _check_end(family, args.start, end, highest)
    except ValueError as error:
        print(f"apriltag-gen: {error}", file=sys.stderr)
        return 2

    tag_ids = list(range(args.start, end + 1))
    output = Path(args.output) if args.output else default_output(
        family, tag_mm, paper_name, args.start, end, title
    )

    try:
        pages, first_grid, other_grid = sheet.build_pdf(
            output, family, tag_ids, tag_mm, gap_mm, margin_mm, page_mm,
            paper_name, label=args.labels, guides=args.guides, ruler=args.ruler,
            title=title,
        )
    except ValueError as error:
        print(f"apriltag-gen: {error}", file=sys.stderr)
        return 2

    print(
        f"{output}: {len(tag_ids)} tags ({args.start}..{end}) of {family} "
        f"at {tag_mm:g} mm on {pages} {paper_name} page(s)"
    )
    print(
        f"  page 1 holds {first_grid.columns}x{first_grid.rows}"
        f"={first_grid.capacity}, later pages "
        f"{other_grid.columns}x{other_grid.rows}={other_grid.capacity}; "
        f"gap {gap_mm:.2f} mm, cell {tag_mm / cells:.3f} mm"
    )

    if args.manifest is not None:
        manifest_path = (
            output.with_suffix(".manifest.json")
            if args.manifest is True else Path(args.manifest)
        )
        built = manifest_mod.build_manifest(
            family, tag_ids, tag_mm, gap_mm, page_mm, paper_name,
            first_grid, other_grid,
        )
        manifest_mod.write_manifest(manifest_path, built)
        print(f"  manifest: {manifest_path} ({len(built['tags'])} tags)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
