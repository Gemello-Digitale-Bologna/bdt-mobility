"""Overview: the indicators of the active scenario against the scenario without the policy, in
colored blocks of tiles, one per row declared by the modules (``overview_rows``, see
:mod:`~bdt_mobility.simulation.ui.modules`); each tile explains its indicator (its help) and
links to the page that details it, opened with the state of the tile (e.g. its case)."""

import streamlit as st

from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules import MODULES
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.widgets import dimension, dimension_title


def _open(state):
    st.session_state.update(state)


def _tile(column, page, key, state=None, **metric):
    """``st.metric`` of ``metric`` with a link to ``page`` on its right, opened with the session
    ``state``."""
    with column.container(key=f"tile_{key}", border=True, horizontal=True,
                          vertical_alignment="center"):
        st.metric(**metric, width="stretch")
        if st.button(t("overview_open"), key=f"open_{key}",
                     icon=":material/arrow_forward:", type="tertiary", help=page.title,
                     on_click=_open, args=(state or {},)):
            st.switch_page(page)


def render(ctx, pages):
    """``pages``: ``{url_path: page}`` of the navigation, for the links of the tiles."""
    st.header(t("nav_overview"))
    result = scenarios.active_result()
    for module in MODULES:
        for row in module.overview_rows(ctx, result):
            with dimension(row["page"], tinted=True):  # a block per dimension
                dimension_title(row["title"], st.subheader)
                st.caption(row["caption"])
                for column, tile in zip(st.columns(len(row["tiles"])), row["tiles"]):
                    _tile(column, pages[row["page"]], **tile)
