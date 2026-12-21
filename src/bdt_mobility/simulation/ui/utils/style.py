"""The style of the figures, shared by the modules: the light or dark theme of the app, the
colors that follow it, the colors of the dimensions, the map style and the legend on top."""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import NamedTuple

import streamlit as st

__all__ = ["PALETTES", "TOP_LEGEND", "Palette", "color_scale", "current_dimension",
           "dimension_color", "highlight_color", "in_dimension", "ink", "map_style", "theme",
           "tint"]


class Palette(NamedTuple):
    """The color of a dimension on the light and on the dark theme: its titles, widgets,
    values with the policy and maps."""

    light: str
    dark: str


#: The palette of each page of a dimension, by its ``url_path``. No green nor red: they mark
#: the better and the worse.
PALETTES = {
    "transport": Palette("#08519c", "#4292c6"),
    "emissions": Palette("#252525", "#e0e0e0"),
    "ethics": Palette("#54278f", "#9e9ac8"),
}

# The dimension being drawn (widgets.dimension); outside one, e.g. a figure in a test, transport.
_DIMENSION = ContextVar("dimension", default="transport")
#: Outline of the area picked on a map, against the light or the dark map.
HIGHLIGHT_COLOR = {"light": "#000000", "dark": "#ffffff"}
#: Horizontal legend above the plot area.
TOP_LEGEND = dict(title_text=None, orientation="h", yanchor="bottom", y=1.0, x=0)


def theme():
    """``"light"`` or ``"dark"``: the theme of the app (kept by ``ui.frame.watch_theme``)."""
    return "dark" if st.session_state.get("__theme_type__") == "dark" else "light"


def map_style():
    return "carto-darkmatter" if theme() == "dark" else "carto-positron"


def ink():
    """Line color of the time series: black on the light theme, white on the dark one."""
    return "white" if theme() == "dark" else "black"


@contextmanager
def in_dimension(page):
    """Draw in the dimension of ``page`` (a key of :data:`PALETTES`): its color for the figures
    drawn inside."""
    token = _DIMENSION.set(page)
    try:
        yield
    finally:
        _DIMENSION.reset(token)


def current_dimension():
    """The page of the dimension being drawn (:func:`in_dimension`)."""
    return _DIMENSION.get()


def dimension_color(page=None):
    """The color of the dimension of ``page`` (the current one by default) on the theme."""
    palette = PALETTES[page or current_dimension()]
    return palette.dark if theme() == "dark" else palette.light


def tint(alpha, page=None):
    """:func:`dimension_color` with opacity ``alpha``, as CSS ``rgba``."""
    hex_color = dimension_color(page)
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r}, {g}, {b}, {alpha})"


def color_scale():
    """The scale of the maps of the current dimension: from its light tint to its color, so
    that more is darker on the light theme and brighter on the dark one."""
    return [[0, tint(0.1)], [1, tint(1.0)]]


def highlight_color():
    return HIGHLIGHT_COLOR[theme()]
