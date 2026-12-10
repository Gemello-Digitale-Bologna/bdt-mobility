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
  reference ``a``, each ``(dimension, indicator, value in a, value in b, change, tone)`` (see
  :func:`~bdt_mobility.simulation.ui.utils.format.change`).

The pages of the dashboard gather them from :data:`MODULES`, the charts by id in :data:`CHARTS`
(the comparison draws the pinned ones again). To add a module: its package, as these, and a line
in :data:`MODULES`.
"""

from bdt_mobility.simulation.ui.modules import ethics, transport

__all__ = ["CHARTS", "MODULES"]

MODULES = (transport, ethics)

CHARTS = {chart.id: chart for module in MODULES for chart in module.CHARTS}
assert len(CHARTS) == sum(len(m.CHARTS) for m in MODULES), "chart ids must be unique"
