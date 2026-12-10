"""The fragility module of the dashboard, as ``modules/ethics`` of the model: the fragility of
the population by case and group, by statistical area and by zone.

- :mod:`.indicators`: numbers from the output (levels, raised areas, group means);
- :mod:`.charts`: figures, filters, the map and table of the areas, the charts (``CHARTS``);
- :mod:`.pages`: the Fragility page.
"""

from bdt_mobility.simulation.ui.modules.ethics.charts import CHARTS

__all__ = ["CHARTS"]
