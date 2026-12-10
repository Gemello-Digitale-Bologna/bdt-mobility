"""The names of the model in each language, which the REST API sends with the parameters and the
KPIs (parameters, KPIs, cases and indicators of the fragility): :func:`translate`, without
Streamlit, in the language of the request.

The texts of the dashboard are in :mod:`bdt_mobility.simulation.ui.i18n`, which reads these too.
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
