"""The `dinrail` command: `dinrail check FILE` and `dinrail build FILE`.

Both run the file, and take each BackPanel and Door that has a name in it, such as `panel` in
`with BackPanel(...) as panel:`. The file runs under a name of its own, so what is under
`if __name__ == "__main__":` doesn't.

`check` prints the findings and writes nothing. `build` also writes the drawings and the lists. With
one panel and one door, pump.py makes pump.svg and pump-door.svg. With more of a kind, each has the
name of its variable, as in pump-left.svg.

The exit code is 1 with an error, with a warning and `--strict`, or when a file can't be written. It
is 2 when there is nothing to draw.
"""

from __future__ import annotations

import argparse
import runpy
import sys
import traceback
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

from . import __version__
from ._parts import LayoutError
from ._scene import Scene
from ._tree import BackPanel, Door

Drawing = BackPanel | Door


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    file: Path = args.file
    if not file.is_file():
        print(f"dinrail: there is no file {file}", file=sys.stderr)
        return 2
    try:
        drawings = _drawings(file)
    except LayoutError as error:
        print(f"{_where(error, file)}: error: {error}", file=sys.stderr)
        return 1
    if not drawings:
        text = "has no BackPanel or Door with a name, as in `with BackPanel(...) as panel:`."
        print(f"dinrail: {file} {text}", file=sys.stderr)
        return 2

    count: Counter[str] = Counter()
    failed = False
    for name, block in drawings.items():
        scene, findings = _drawn(block, getattr(args, "tables", True))
        for finding in findings:
            print(finding, file=sys.stderr)
            count[finding.level] += 1
        if args.command == "build":
            folder = args.out or file.parent
            folder.mkdir(parents=True, exist_ok=True)
            formats = ("svg", "pdf", "dxf") if args.dxf else ("svg", "pdf")
            failed |= not _write(block, scene, folder / name, formats)
    errors, warnings = count["error"], count["warning"]
    said = [_many(errors, "error"), _many(warnings, "warning")]
    if count["info"]:
        said.append(f"{_many(count['info'], 'note')} to read")
    print(", ".join(said))
    return int(failed or errors > 0 or (args.strict and warnings > 0))


def _parser() -> argparse.ArgumentParser:
    about = "Check or draw the control panels and doors of a Python file."
    parser = argparse.ArgumentParser(prog="dinrail", description=about)
    parser.add_argument("--version", action="version", version=f"dinrail {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("check", "Print the findings, and write nothing."),
        ("build", "Write each drawing as SVG and PDF, and its lists as CSV."),
    ):
        command = commands.add_parser(name, help=text, description=text)
        command.add_argument("file", type=Path, help="the layout file, such as pump.py")
        command.add_argument("--strict", action="store_true", help="exit with 1 on a warning too")
        if name == "build":
            command.add_argument("--dxf", action="store_true", help="write each drawing as DXF too")
            command.add_argument(
                "--no-tables",
                dest="tables",
                action="store_false",
                help="draw only the panel or door, to put in another document",
            )
            command.add_argument("--out", type=Path, help="the folder (default: that of the file)")
    return parser


def _drawings(file: Path) -> dict[str, Drawing]:
    """Each panel and door of the file, by the name of its drawing."""
    folder = str(file.resolve().parent)  # for the files beside it that it imports
    sys.path.insert(0, folder)
    try:
        names = runpy.run_path(str(file), run_name="dinrail_build")
    finally:
        sys.path.remove(folder)
    found: dict[int, tuple[str, Drawing]] = {}
    for name, value in names.items():
        # Not a panel that it imports: that one is drawn from its own file.
        if (
            isinstance(value, BackPanel | Door)
            and Path(value.site.file).resolve() == file.resolve()
        ):
            found.setdefault(id(value), (name, value))
    count = Counter(type(value) for _, value in found.values())
    drawings: dict[str, Drawing] = {}
    for name, value in found.values():
        only = "-door" if isinstance(value, Door) else ""
        drawings[file.stem + (only if count[type(value)] == 1 else f"-{name}")] = value
    return drawings


def _drawn(block: Drawing, tables: bool) -> tuple[Scene, tuple]:
    from ._picture import left_out

    if isinstance(block, Door):
        from ._draw_door import scene_of_door

        door = block.layout()
        lost = () if tables else left_out(block.notes, block.site)
        return scene_of_door(door, tables), (*door.findings, *lost)
    from ._draw import notes_of, scene_of

    layout = block.layout()
    lost = () if tables else left_out(notes_of(layout), block.site)
    return scene_of(layout, tables), (*layout.findings, *lost)


def _write(block: Drawing, scene: Scene, base: Path, formats: Sequence[str]) -> bool:
    """Write the drawing and its lists. Return False if one of them couldn't be written."""
    from ._files import write

    def one(make: Callable[[], None]) -> bool:
        try:
            make()
        except LayoutError as error:
            print(f"error: {error}", file=sys.stderr)
            return False
        except OSError as error:  # on Windows, a PDF that is open in Acrobat
            why = "Is it open in another program?" if isinstance(error, PermissionError) else ""
            print(f"error: can't write {error.filename}. {why}".rstrip(), file=sys.stderr)
            return False
        return True

    results = [
        *(
            one(lambda kind=kind: write(scene, base.with_name(f"{base.name}.{kind}"), block.units))
            for kind in formats
        ),
        one(lambda: block.save_lists(base)),
    ]
    if any(results):
        print(
            f"wrote {base} ({', '.join(k for k, ok in zip((*formats, 'lists'), results, strict=True) if ok)})"
        )
    return all(results)


def _where(error: LayoutError, file: Path) -> str:
    """The line of the file that made the error."""
    for frame in reversed(traceback.extract_tb(error.__traceback__)):
        if Path(frame.filename).resolve() == file.resolve():
            return f"{file}:{frame.lineno}"
    return str(file)


def _many(count: int, word: str) -> str:
    return f"{count} {word}{'s' * (count != 1)}"
