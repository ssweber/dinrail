"""Write a scene to a file, in the format that the end of its name says."""

from __future__ import annotations

import sys
from pathlib import Path

from ._parts import LayoutError
from ._scene import Scene


def write(scene: Scene, path: str | Path, units: str) -> None:
    path = Path(path)
    match path.suffix.lower():
        case ".svg" | "":
            from ._svg import as_svg

            path.write_text(as_svg(scene), encoding="utf-8", newline="\n")
        case ".pdf":
            from ._pdf import as_pdf, missing

            path.write_bytes(as_pdf(scene, units))
            if lost := missing(scene):
                print(f'info: A PDF lacks {" ".join(lost)}, and has "?" there.', file=sys.stderr)
        case ".dxf":
            from ._dxf import as_dxf

            path.write_bytes(as_dxf(scene, units))
        case other:
            raise LayoutError(f"dinrail writes .svg, .pdf and .dxf, not {other}.")
