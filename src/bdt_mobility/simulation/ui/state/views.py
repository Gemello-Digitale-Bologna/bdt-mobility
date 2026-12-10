"""The settings of every view, kept while visiting the other pages and across languages."""

import streamlit as st

__all__ = ["VIEW", "keep_view_state", "view_key"]

#: Prefix of the keys of the widgets whose value outlives their page (:func:`view_key`).
VIEW = "view_"


def view_key(page, name, default):
    """Key of the widget ``name`` of ``page``, starting at ``default``: its value outlives the
    page (:func:`keep_view_state`). The widget takes no default of its own."""
    key = f"{VIEW}{page}_{name}"
    st.session_state.setdefault(key, default)
    return key


def keep_view_state():
    """Keep the settings of every page: Streamlit drops the state of the widgets not drawn in a
    run (those of the other pages), unless it is written back at every run."""
    for key in [k for k in st.session_state if str(k).startswith(VIEW)]:
        st.session_state[key] = st.session_state[key]
