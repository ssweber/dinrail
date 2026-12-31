"""A drawing for another tool to place on a page of its own, such as ferrule on a sheet.

The other tool needs to know nothing about the shapes: it gets finished SVG and finished PDF. It calls
`picture()` on a panel, a door or the `table` of one, and imports nothing from here. So the names of
the fields are a promise. Add one, but don't change what one means.

The other tool knows the scale, so it can ask for larger text: `picture(text=6)` has tags of up to
6 mm at full size. The `text` of what it gets says how large they are.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ._layout import Finding
from ._scene import Scene, shifted
from ._tree import Site


@dataclass(frozen=True)
class Picture:
    """A drawing at full size, without the tables. The origin is its top left corner, and y is down."""

    width: float  # in mm, as every number in `svg` and `pdf`
    height: float
    svg: str  # elements for inside <svg viewBox="0 0 {width} {height}">, with their styles inline
    pdf: str  # the operators of a content stream, in ASCII
    pdf_resources: str  # the dictionary that `pdf` needs, with no reference to another object
    findings: tuple[Finding, ...]  # each with `level`, `text` and `where`
    notes: tuple[str, ...] = ()  # what someone has to know, and can't see on the drawing
    text: float = 0.0  # the size of a tag, in mm at full size. No text but a banner is larger


class Table:
    """The findings, the lists and the notes of a panel or a door, as a drawing without the panel or
    the door. At the scale of the other one, its texts have the same size.
    """

    def __init__(
        self, scene: Callable[[float | None], tuple[Scene, tuple[Finding, ...]]], site: Site
    ) -> None:
        self._scene, self._site = scene, site

    def picture(self, text: float | None = None) -> Picture:
        """Return the tables for another tool to place on a page of its own, such as ferrule. With the
        same `text`, they have the size that the panel or the door has.
        """
        scene, findings = self._scene(text)
        return picture_of(scene, findings, (), self._site)


def left_out(notes: tuple[str, ...], site: Site) -> tuple[Finding, ...]:
    """The notes that the drawing alone doesn't have."""
    if not notes:
        return ()
    each = "; ".join(note.rstrip(".") for note in notes)
    return (Finding("info", f"Only the tables say this, not the drawing: {each}.", site),)


def picture_of(
    scene: Scene, findings: tuple[Finding, ...], notes: tuple[str, ...], site: Site
) -> Picture:
    from . import _pdf, _svg

    findings = (*findings, *left_out(notes, site))
    shapes = tuple(shifted(shape, -scene.x, -scene.y) for shape in scene.shapes)
    scene = Scene(0.0, 0.0, scene.width, scene.height, shapes, scene.em)
    if lost := _pdf.missing(scene):
        text = f'A PDF lacks {" ".join(lost)}, and has "?" there.'
        findings = (*findings, Finding("info", text, site))
    return Picture(
        scene.width,
        scene.height,
        _svg.as_part(scene),
        _pdf.as_part(scene),
        _pdf.RESOURCES,
        findings,
        notes,
        scene.em,
    )
