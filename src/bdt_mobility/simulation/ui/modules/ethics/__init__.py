"""The fragility module of the dashboard, as ``modules/ethics`` of the model: the fragility of
the population by case and group, by statistical area and by zone.

- :mod:`.indicators`: numbers from the output (levels, raised areas, group means);
- :mod:`.charts`: figures, filters, the map and table of the areas, the charts (``CHARTS``);
- :mod:`.overview`: its rows in the overview and in the comparison;
- :mod:`.pages`: the Fragility page.
"""

from bdt_mobility.simulation.ui.module import Module
from bdt_mobility.simulation.ui.modules.ethics.charts import CHARTS
from bdt_mobility.simulation.ui.modules.ethics.i18n import en, it
from bdt_mobility.simulation.ui.modules.ethics.overview import comparison_rows, overview_rows
from bdt_mobility.simulation.ui.modules.ethics.pages import pages

__all__ = ["MODULE"]

MODULE = Module(title="nav_group_ethics", texts={"it": it, "en": en}, charts=CHARTS,
                pages=pages, overview_rows=overview_rows, comparison_rows=comparison_rows)
