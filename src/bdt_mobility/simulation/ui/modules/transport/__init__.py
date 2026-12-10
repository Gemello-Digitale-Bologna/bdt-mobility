"""The transport module of the dashboard, as ``modules/transport`` of the model: the inflow, the
traffic and the emissions of the circulating vehicles.

- :mod:`.indicators`: numbers from the output (the peak of the emissions, the fleet effect);
- :mod:`.series`: what the series share: figures, visualization settings, KPIs, CSV;
- :mod:`.charts`: the charts of the module (``CHARTS``);
- :mod:`.pages`: the Transport and Emissions pages.
"""

from bdt_mobility.simulation.ui.modules.transport.charts import CHARTS

__all__ = ["CHARTS"]
