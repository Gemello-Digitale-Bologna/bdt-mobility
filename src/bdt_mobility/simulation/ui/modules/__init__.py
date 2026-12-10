"""The modules of the dashboard, one per module of the model (``bdt_mobility.modules``):
:mod:`.transport` and :mod:`.ethics`. A module holds all that it shows: its indicators, charts
and pages; who works on one does not touch the others.

What a module declares is gathered here: :data:`CHARTS`, the charts of every module by id (the
comparison draws the pinned ones again).
"""

from bdt_mobility.simulation.ui.modules import ethics, transport

__all__ = ["CHARTS", "MODULES"]

MODULES = (transport, ethics)

CHARTS = {chart.id: chart for module in MODULES for chart in module.CHARTS}
assert len(CHARTS) == sum(len(m.CHARTS) for m in MODULES), "chart ids must be unique"
