"""dinrail: control panel layouts as code. See docs/prd.md for the plan."""

from importlib.metadata import version

from ._tree import (
    Door,
    LayoutError,
    Spacing,
    Subpanel,
    bracket,
    column,
    device,
    dinrail,
    duct,
    row,
    spacer,
)

__version__ = version("dinrail")

__all__ = [
    "Subpanel",
    "Door",
    "LayoutError",
    "Spacing",
    "bracket",
    "column",
    "device",
    "dinrail",
    "duct",
    "row",
    "spacer",
]
