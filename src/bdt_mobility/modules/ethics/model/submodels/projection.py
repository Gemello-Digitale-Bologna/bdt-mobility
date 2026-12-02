"""Statistical areas -> simulation zones — [H.5] ProjectionModel."""

from __future__ import annotations

import numpy as np
import pandas as pd
from civic_digital_twins.dt_model import (
    ConstIndex,
    Index,
    Model,
    config,
    define,
    inputs,
    outputs,
)

from bdt_mobility.model.axis import (
    AREA_AXIS,
    POPULATION_AXES,
    ZONE_IN_AXIS,
    AreaGroupIndex,
    ZoneInGroupIndex,
)

from ..utils.data_loader import projection_matrix

# ---------------------------------------------------------------------------
# [H.5] ProjectionModel
# ---------------------------------------------------------------------------


@define("Projection")
class ProjectionModel(Model):
    """``zone = Σ weight · area / Σ weight``, ``weight = share · residents``: the share of the
    area inside the zone (crosswalk) times the area's residents of the group.

    ``covered`` is 1, per group, on the zones with residents of the group in their statistical
    areas; the others get 0, and their value 0 means "no data", not "no change".

    Parameters
    ----------
    area_values :
        Values per area and group.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`ProjectionModel`."""

        area_values: AreaGroupIndex

    @outputs
    class Outputs:
        """Outputs of :class:`ProjectionModel`."""

        zone_values: ZoneInGroupIndex
        covered: Index

    @config
    class Config:
        # zone, area, weight rows (from :func:`data_loader.zone_crosswalk`).
        crosswalk: pd.DataFrame
        zones: np.ndarray
        areas: np.ndarray
        # (area, *POPULATION_SHAPE) residents per group, same order as ``areas``
        residents: np.ndarray
        name: str = "zone values"

    def compute(self, inputs: Inputs, config: Config) -> Outputs:
        share = projection_matrix(config.crosswalk, config.zones, config.areas)
        matrix = share.reshape(*share.shape, *[1] * len(POPULATION_AXES)) * config.residents
        totals = matrix.sum(axis=1, keepdims=True)
        weights = matrix / np.where(totals > 0, totals, 1.0)
        covered = totals[:, 0] > 0
        area_to_zone = ConstIndex(
            f"area to zone {config.name}",
            weights,
            axes=(ZONE_IN_AXIS, AREA_AXIS, *POPULATION_AXES),
        )
        return ProjectionModel.Outputs(
            zone_values=ZoneInGroupIndex(
                config.name, (area_to_zone * inputs.area_values).sum(axis=AREA_AXIS)
            ),
            covered=ConstIndex(
                f"covered zones {config.name}",
                covered.astype(float),
                axes=(ZONE_IN_AXIS, *POPULATION_AXES),
            ),
        )
