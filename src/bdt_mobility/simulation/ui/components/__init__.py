"""The components of the dashboard, one per dimension: ``transport``, ``emissions`` and ``ethics``
(the fragility). Each one draws its views and declares its charts in ``CHARTS``
(``{id: Chart}``), which :mod:`~bdt_mobility.simulation.ui.charts` gathers in one registry."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from bdt_mobility.simulation.session_lang import t

__all__ = ["Chart", "text"]


@dataclass(frozen=True)
class Chart:
    """A chart of a focus page, all from the parameters of its view (``params``, plain values:
    the zones and time of the settings, the case and group of the fragility…), so that it can be
    drawn again for another scenario.

    ``title(ctx, params)`` and ``description(ctx, params)`` (how to read it), in the current
    language; ``help``: the key of the help of its title; ``draw(ctx, result, params, key)`` in
    the current container (``key`` prefixes the keys of its elements);
    ``download(ctx, result, params)`` opens the dialog of its CSV.
    """

    title: Callable[[Any, dict], str]
    draw: Callable[[Any, Any, dict, str], None]
    description: Callable[[Any, dict], str] | None = None
    help: str | None = None
    download: Callable[[Any, Any, dict], None] | None = None


def text(key):
    """A ``description`` that does not depend on the parameters: the text ``key``."""
    return lambda ctx, params: t(key)
