"""The transport module of the dashboard, as ``modules/transport`` of the model: the inflow, the
traffic and the emissions of the circulating vehicles.

- :mod:`.indicators`: numbers from the output (the peak of the emissions, the zones in drop);
- :mod:`.plots`: the figures of the series, as in the first dashboard;
- :mod:`.series`: what the series share: visualization settings, KPIs, CSV;
- :mod:`.charts`: the charts of the module (``CHARTS``);
- :mod:`.overview`: its rows in the overview and in the comparison;
- :mod:`.pages`: the Transport and Emissions pages.
"""

from bdt_mobility.simulation.ui.modules.transport.charts import CHARTS
from bdt_mobility.simulation.ui.modules.transport.overview import comparison_rows, overview_rows
from bdt_mobility.simulation.ui.modules.transport.pages import pages

__all__ = ["CHARTS", "comparison_rows", "overview_rows", "pages"]
