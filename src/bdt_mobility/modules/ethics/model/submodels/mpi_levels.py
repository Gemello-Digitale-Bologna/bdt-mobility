"""Fragility levels sub-model — [H.6] MpiLevelsModel."""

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
    AREA_YEAR_AXIS,
    CITIZENSHIP_AXIS,
    FRAGILITY_THRESHOLD_AXIS,
    GENDER_AXIS,
    POPULATION,
    POPULATION_AXES,
    POPULATION_SHAPE,
    AreaGroupIndex,
)

from ..utils.data_loader import group_array
from ..utils.indicators import Case, StructuralIndicator
from ..utils.normalization import Normalization
from .normalization import NormalizationModel

# Thresholds around the center, in σ: levels 0 Very Low, 1 Low, 2 Medium, 3 High, 4 Very High.
LEVEL_OFFSETS = (-1.0, -0.5, 0.5, 1.0)

# ---------------------------------------------------------------------------
# [H.6] MpiLevelsModel
# ---------------------------------------------------------------------------


@define("MpiLevels")
class MpiLevelsModel(Model):
    """Thresholds of the fragility levels, ``center + offset · σ`` (``LEVEL_OFFSETS``): the same
    for every group, area or zone, baseline or modified MPI (read with :func:`fragility_levels`).
    ``center`` is the MPI of the reference area: structural indicators at the base of their
    normalization (their reference value), perceived ones as in the data. ``σ`` is the
    spread of the baseline MPI of the total group over the areas (ddof 1); with
    ``history_years``, over the areas of every year (AMPI, a scale fixed in time).

    Parameters
    ----------
    mpi_weights :
        MPI weight per indicator.
    baseline_mpi :
        MPI per area and group, without the policy.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`MpiLevelsModel`."""

        mpi_weights: Index
        baseline_mpi: AreaGroupIndex

    @outputs
    class Outputs:
        """Outputs of :class:`MpiLevelsModel`."""

        thresholds: Index

    @config
    class Config:
        case: Case
        # Indicator columns of the case over every year (from :func:`data_loader.load_indicators`).
        data: pd.DataFrame
        year: str
        technique: Normalization
        # Years of σ, e.g. AMPI_YEARS with ampi_range; None: ``year`` only, from ``baseline_mpi``.
        history_years: tuple[str, str] | None = None

    def compute(self, inputs: Inputs, config: Config) -> Outputs:
        case = config.case
        rows = config.data[config.data["anno"] == config.year]
        reference = ConstIndex(
            f"reference indicators {case.name}",
            np.array([
                config.technique(config.data, i, config.year).base
                if isinstance(i, StructuralIndicator) else float(rows[i.name].iloc[0])
                for i in case.indicators
            ]),
            axes=(case.axis,),
        )
        center = Index(
            f"fragility center {case.name}", (inputs.mpi_weights * reference).sum(axis=case.axis)
        )

        total = np.zeros(POPULATION_SHAPE)
        total[tuple(e.TOTAL for e in POPULATION.values())] = 1.0
        total_group = ConstIndex(f"total group {case.name}", total, axes=POPULATION_AXES)
        spread_mpi, areas, rows_axis = inputs.baseline_mpi, len(rows), AREA_AXIS
        if config.history_years is not None:
            history = config.data[config.data["anno"].between(*config.history_years)]
            indicators = ConstIndex(
                f"history indicators {case.name}",
                np.stack([group_array(history, i) for i in case.indicators], axis=1),
                axes=(AREA_YEAR_AXIS, case.axis, *POPULATION_AXES),
            )
            normalized = NormalizationModel(
                inputs=NormalizationModel.Inputs(indicators=indicators),
                config=NormalizationModel.Config(
                    case=case, data=config.data, year=config.year, technique=config.technique
                ),
            ).outputs.normalized_indicators
            spread_mpi = Index(
                f"history MPI {case.name}", (inputs.mpi_weights * normalized).sum(axis=case.axis)
            )
            areas, rows_axis = len(history), AREA_YEAR_AXIS
        total_mpi = Index(
            f"baseline MPI total {case.name}",
            (spread_mpi * total_group).sum(axis=GENDER_AXIS).sum(axis=CITIZENSHIP_AXIS),
            axes=(rows_axis,),
        )
        # Sample std (Bessel's correction): needs at least 2 rows, with 1 it raises
        # ZeroDivisionError. Real data has ~80 areas per year; mind it in small test fixtures.
        sigma = Index(
            f"fragility sigma {case.name}",
            total_mpi.std(axis=rows_axis) * np.sqrt(areas / (areas - 1)),
        )

        offsets = ConstIndex(
            f"fragility offsets {case.name}",
            np.array(LEVEL_OFFSETS),
            axes=(FRAGILITY_THRESHOLD_AXIS,),
        )
        return MpiLevelsModel.Outputs(
            thresholds=Index(
                f"fragility thresholds {case.name}", center + offsets * sigma,
                axes=(FRAGILITY_THRESHOLD_AXIS,),
            )
        )
