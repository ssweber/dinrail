"""A drawing for another tool to place on a page of its own, such as ferrule on a sheet.

The other tool needs to know nothing about the shapes: it gets finished SVG and finished PDF. It calls
`picture()` on a panel, a door or the `table` of one, and imports nothing from here. So the names of
the fields are a promise. Add one, but don't change what one means.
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


class View:
    """A table without its warnings. Another tool places its `picture()`."""

    def __init__(self, picture: Callable[[], Picture]) -> None:
        self._picture = picture

    def picture(self) -> Picture:
        return self._picture()


class BlockView(View):
    """A panel or a door without its warnings, and its `table` without them."""

    def __init__(self, picture: Callable[[], Picture], table: View) -> None:
        super().__init__(picture)
        self.table = table


class Table:
    """The findings, the lists and the notes of a panel or a door, as a drawing without the panel or
    the door. At the scale of the other one, its texts have the same size.
    """

    def __init__(
        self, scene: Callable[[bool], tuple[Scene, tuple[Finding, ...]]], site: Site
    ) -> None:
        self._scene, self._site = scene, site
        self.quiet = View(lambda: self.picture(warnings=False))

    def __call__(self, *, warnings: bool = True) -> Table | View:
        """The table to show in another tool. `warnings=False` leaves its warnings out."""
        return self if warnings else self.quiet

    def picture(self, *, warnings: bool = True) -> Picture:
        """Return the tables for another tool to place on a page of its own, such as ferrule."""
        scene, findings = self._scene(warnings)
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
    )
