"""The texts of the dashboard in the language of the session: :func:`t`.

A text is looked up in the common texts (``it.py``, ``en.py`` here), then in those of each module
(``ui/modules/<module>/i18n``), then in the names of the model that the API sends too
(:mod:`bdt_mobility.simulation.i18n`: parameters, KPIs, cases, indicators). A key belongs to one
table only.
"""

from __future__ import annotations

import functools
import importlib

import streamlit as st

from bdt_mobility.simulation import i18n as model_names
from bdt_mobility.simulation.i18n import DEFAULT_LANG, LANGUAGES
from bdt_mobility.simulation.ui.i18n import en, it

__all__ = ["DEFAULT_LANG", "LANGUAGES", "get_lang", "set_lang", "t", "texts"]

_COMMON = {"it": it, "en": en}


def get_lang() -> str:
    """The language of the session."""
    return st.session_state.get("__lang__", DEFAULT_LANG)


def set_lang(lang: str) -> None:
    """Set the language of the session and run the page again."""
    st.session_state["__lang__"] = lang
    st.rerun()


def _table(module) -> dict[str, str]:
    return {k: v for k, v in vars(module).items() if not k.startswith("_") and isinstance(v, str)}


@functools.cache
def _common(lang: str) -> dict[str, str]:
    return _table(_COMMON[lang])


@functools.cache
def texts(lang: str) -> dict[str, str]:
    """Every text of ``lang``: the common ones, those of the modules, the names of the model.

    Raises
    ------
    ValueError
        If a key is in more than one table.
    """
    # The modules are imported when the first text is read, not with this package: they import t.
    from bdt_mobility.simulation.ui.modules import MODULES

    tables = [_COMMON[lang],
              *(importlib.import_module(f"{module.__name__}.i18n.{lang}") for module in MODULES),
              model_names.LANGUAGES[lang]]
    merged: dict[str, str] = {}
    for table in tables:
        texts_of_table = _table(table)
        twice = sorted(texts_of_table.keys() & merged.keys())
        if twice:
            raise ValueError(f"texts in more than one table: {twice}")
        merged |= texts_of_table
    return merged


def t(key: str) -> str:
    """The text ``key`` in the language of the session; the key itself if it is missing. The
    common texts first: they are read before the modules are imported (e.g. at import)."""
    lang = get_lang()
    common = _common(lang)
    return common[key] if key in common else texts(lang).get(key, key)
