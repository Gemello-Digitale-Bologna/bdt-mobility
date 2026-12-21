"""The texts of the dashboard: the common ones, those of each module, the names of the model."""

from __future__ import annotations

import importlib

import pytest

from bdt_mobility.simulation.i18n import LANGUAGES
from bdt_mobility.simulation.ui.i18n import texts

pytestmark = pytest.mark.unit

TABLES = ["bdt_mobility.simulation.i18n", "bdt_mobility.simulation.ui.i18n",
          "bdt_mobility.simulation.ui.modules.transport.i18n",
          "bdt_mobility.simulation.ui.modules.ethics.i18n"]


def _keys(package, lang):
    table = importlib.import_module(f"{package}.{lang}")
    return {k for k, v in vars(table).items() if not k.startswith("_") and isinstance(v, str)}


@pytest.mark.parametrize("package", TABLES)
def test_every_table_has_the_same_keys_in_every_language(package):
    it, *others = (_keys(package, lang) for lang in LANGUAGES)
    for keys in others:
        assert keys == it, keys ^ it


@pytest.mark.parametrize("lang", list(LANGUAGES))
def test_a_key_is_in_one_table_only(lang):
    every = texts(lang)  # raises on a key in two tables
    assert len(every) == sum(len(_keys(package, lang)) for package in TABLES)
