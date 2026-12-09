"""Session-aware language for the dashboard (tables in :mod:`bdt_mobility.simulation.i18n`)."""

from __future__ import annotations

import streamlit as st

from bdt_mobility.simulation.i18n import DEFAULT_LANG, LANGUAGES, translate

__all__ = ["DEFAULT_LANG", "LANGUAGES", "get_lang", "set_lang", "t"]


def get_lang() -> str:
    """Return current language code from session state."""
    return st.session_state.get("__lang__", DEFAULT_LANG)


def set_lang(lang: str) -> None:
    """Set current language and trigger rerun."""
    st.session_state["__lang__"] = lang
    st.rerun()


def t(key: str) -> str:
    """Translate a key to the current language.

    Falls back to the key itself if the translation is missing.
    """
    return translate(key, get_lang())
