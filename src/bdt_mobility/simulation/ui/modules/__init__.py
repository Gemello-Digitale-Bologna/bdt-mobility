"""The modules of the dashboard, one per module of the model (``bdt_mobility.modules``):
:mod:`.transport` and :mod:`.ethics`. A module holds all that it shows; who works on one does not
touch the others. Each one declares what it offers as ``MODULE``, a
:class:`~bdt_mobility.simulation.ui.module.Module`, in its ``__init__.py``: its texts, charts,
pages, rows of the overview and of the comparison.

The pages of the dashboard gather them from :data:`MODULES`, the charts by id in :data:`CHARTS`
(the comparison draws the pinned ones again).

How to, inside one module (``<m>`` below), with its texts in ``<m>/i18n/it.py`` and ``en.py``:

- **a chart**: its figure (Plotly), a ``Chart`` in ``<m>/charts.py`` and in its ``CHARTS``, a
  ``chart_section`` in a page of ``<m>/pages.py``. Keep it plain: a function per chart, no
  helper until the same lines repeat;
- **a page**: a function in ``<m>/pages.py`` and its ``st.Page`` in ``pages(ctx)``, its id a
  constant of that file; the menu lists it under the module's ``title``. Its colors: a
  ``Palette`` in ``utils.style.PALETTES`` under its id; its title in ``widgets.dimension_title``;
- **a tile of the overview**: a dict in ``<m>/overview.py`` (``overview_rows``) and, to compare
  it, a ``ComparisonRow`` in ``comparison_rows``; a number from the output in
  ``<m>/indicators.py`` (numpy, with a test), returning a small frozen dataclass, with a
  ``BeforeAfter`` (``utils/before_after.py``) for a value without and with the policy;
- **a setting kept by the page**: the widget's key from ``state.views.view_key``;
- **a module**: its package, as these, with its ``MODULE``, and a line in :data:`MODULES`.

Draw with plain Streamlit (no CSS); the buttons follow :mod:`~bdt_mobility.simulation.ui.widgets`.
"""

from bdt_mobility.simulation.ui.modules import ethics, transport

__all__ = ["CHARTS", "MODULES"]

MODULES = (transport.MODULE, ethics.MODULE)

CHARTS = {chart.id: chart for module in MODULES for chart in module.charts}
assert len(CHARTS) == sum(len(m.charts) for m in MODULES), "chart ids must be unique"
