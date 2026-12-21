"""What a module of the dashboard offers (:class:`Module`), one per module of the model; the
common pages gather it from :data:`bdt_mobility.simulation.ui.modules.MODULES`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType
from typing import Any

__all__ = ["Module"]


def _no_rows(*args) -> list:
    return []


@dataclass(frozen=True)
class Module:
    """A module of the dashboard, declared as ``MODULE`` in the ``__init__.py`` of its package.

    ``title``: the key of its name, the heading of its pages in the menu;
    ``texts``: its tables of texts by language (``{"it": it, "en": en}``, modules of ``i18n/``);
    ``charts``: its :class:`~bdt_mobility.simulation.ui.charts.Chart`, ids unique among the
    modules; ``pages(ctx)``: its ``st.Page``, the ``url_path`` as id;
    ``overview_rows(ctx, result)``: its rows of the overview, each
    ``dict(title, caption, page, tiles)``, ``page`` the ``url_path`` the tiles link to (its
    color, if a dimension, in ``utils.style.PALETTES``), a tile the
    keyword arguments of ``st.metric`` with a ``key`` and, optionally, the session ``state`` its
    page opens with; ``comparison_rows(ctx, a, b)``: its
    :class:`~bdt_mobility.simulation.ui.utils.format.ComparisonRow` of the scenario ``b`` against
    the reference ``a``. A module without rows leaves them out.
    """

    title: str
    texts: dict[str, ModuleType]
    charts: tuple
    pages: Callable[[Any], list]
    overview_rows: Callable[[Any, Any], list[dict]] = _no_rows
    comparison_rows: Callable[[Any, Any, Any], list] = _no_rows
