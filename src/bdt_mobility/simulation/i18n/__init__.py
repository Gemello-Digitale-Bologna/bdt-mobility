"""Translation tables shared by the dashboard and the REST API.

Streamlit-free: the dashboard's session-aware ``t()`` lives in
:mod:`bdt_mobility.simulation.session_lang`, the API calls :func:`translate` with the
language of the request.
"""

from __future__ import annotations

from types import ModuleType

from . import en, it

LANGUAGES: dict[str, ModuleType] = {"it": it, "en": en}
DEFAULT_LANG = "it"


def translate(key: str, lang: str = DEFAULT_LANG) -> str:
    """Return the translation of *key* in *lang*; the key itself if it is missing.

    Raises
    ------
    KeyError
        If *lang* is not one of :data:`LANGUAGES`.
    """
    return getattr(LANGUAGES[lang], key, key)
