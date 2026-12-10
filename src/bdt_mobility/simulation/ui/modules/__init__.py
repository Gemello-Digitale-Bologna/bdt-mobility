"""The modules of the dashboard, one per module of the model (``bdt_mobility.modules``):
:mod:`.transport` and :mod:`.ethics`. A module holds all that it shows; who works on one does not
touch the others. Each one declares, in its ``__init__.py``:

- ``CHARTS``: its charts (:class:`~bdt_mobility.simulation.ui.charts.Chart`);
- ``pages(ctx)``: its pages (``st.Page``), the ``url_path`` as id;
- ``overview_rows(ctx, result)``: its rows in the overview, each
  ``dict(title, caption, page, tiles)``: ``page`` the ``url_path`` the tiles link to, a tile the
  keyword arguments of ``st.metric`` with a ``key`` and, optionally, the session ``state`` its
  page opens with;
- ``comparison_rows(ctx, a, b)``: its rows in the comparison of the scenario ``b`` against the
  reference ``a``, each a :class:`~bdt_mobility.simulation.ui.utils.format.ComparisonRow`.

The pages of the dashboard gather them from :data:`MODULES`, the charts by id in :data:`CHARTS`
(the comparison draws the pinned ones again).

How to, inside one module (``<m>`` below), with its texts in ``<m>/i18n/it.py`` and ``en.py``:

- **a chart**: its figure (Plotly), a ``Chart`` in ``<m>/charts.py`` and in its ``CHARTS``, a
  ``chart_section`` in a page of ``<m>/pages.py``. Keep it plain: a function per chart, no
  helper until the same lines repeat;
- **a page**: a function in ``<m>/pages.py`` and its ``st.Page`` in ``pages(ctx)``, its id a
  constant of that file;
- **a tile of the overview**: a dict in ``<m>/overview.py`` (``overview_rows``) and, to compare
  it, a ``ComparisonRow`` in ``comparison_rows``; a number from the output in
  ``<m>/indicators.py`` (numpy, with a test);
- **a setting kept by the page**: the widget's key from ``state.views.view_key``;
- **a module**: its package, as these, and a line in :data:`MODULES`.

Draw with plain Streamlit (no CSS); the buttons follow :mod:`~bdt_mobility.simulation.ui.widgets`.
"""

from bdt_mobility.simulation.ui.modules import ethics, transport

__all__ = ["CHARTS", "MODULES"]

MODULES = (transport, ethics)

CHARTS = {chart.id: chart for module in MODULES for chart in module.CHARTS}
assert len(CHARTS) == sum(len(m.CHARTS) for m in MODULES), "chart ids must be unique"
