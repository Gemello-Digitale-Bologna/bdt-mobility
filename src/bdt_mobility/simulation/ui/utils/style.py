"""The style of the figures, shared by the modules: the light or dark theme of the app, the
colors that follow it, the map style and the legend on top."""

import streamlit as st

__all__ = ["TOP_LEGEND", "highlight_color", "ink", "map_style", "policy_color", "theme"]

#: Color of the values with the policy (bars, histograms).
POLICY_COLOR = {"light": "#a50f15", "dark": "#ef3b2c"}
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


def policy_color():
    return POLICY_COLOR[theme()]


def highlight_color():
    return HIGHLIGHT_COLOR[theme()]
