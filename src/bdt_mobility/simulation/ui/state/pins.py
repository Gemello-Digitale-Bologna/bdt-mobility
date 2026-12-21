"""Charts pinned to the comparison: a chart of :data:`~bdt_mobility.simulation.ui.charts.CHARTS`
with the parameters of the view it was pinned from (case, group, area, zones, time…).

The same chart with other parameters is another pin: e.g. the groups of two statistical areas,
or one case for two population groups. The pins live in the session, in pinning order.
"""

from __future__ import annotations

import hashlib

import streamlit as st

__all__ = ["clear", "is_pinned", "pin_id", "pins", "toggle", "unpin"]

_KEY = "__pinned__"


def pins() -> list[dict]:
    """``[{"id", "chart", "params", "page"}]``, in pinning order; ``page``: the dimension it
    was pinned from, for its colors."""
    return st.session_state.setdefault(_KEY, [])


def pin_id(chart_id: str, params: dict) -> str:
    """Id of the chart with these parameters, stable across runs (also a widget key)."""
    text = repr((chart_id, sorted(params.items())))
    return hashlib.md5(text.encode()).hexdigest()[:12]


def is_pinned(chart_id: str, params: dict) -> bool:
    return any(p["id"] == pin_id(chart_id, params) for p in pins())


def toggle(chart_id: str, params: dict, page: str) -> None:
    """Pin the chart with these parameters, from the dimension of ``page``, or unpin it if
    pinned."""
    pid = pin_id(chart_id, params)
    if is_pinned(chart_id, params):
        unpin(pid)
    else:
        pins().append({"id": pid, "chart": chart_id, "params": dict(params), "page": page})


def unpin(pid: str) -> None:
    st.session_state[_KEY] = [p for p in pins() if p["id"] != pid]


def clear() -> None:
    st.session_state[_KEY] = []
