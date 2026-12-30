"""dinrail: control panel layouts as code. See docs/prd.md for the plan."""

from importlib.metadata import version

from ._tree import (
    BackPanel,
    LayoutError,
    Spacing,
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
    "BackPanel",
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
