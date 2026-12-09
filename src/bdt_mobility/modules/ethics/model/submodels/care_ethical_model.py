"""[H] CareEthicalModel, the ethical case model of the care time effect (elderly, minors)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from civic_digital_twins.dt_model import (
    ConstIndex,
    Index,
    Model,
    config,
    define,
    expose,
    inputs,
    outputs,
)

from bdt_mobility.model.axis import (
    AREA_AXIS,
    POPULATION_AXES,
    ZONE_IN_AXIS,
    AreaGroupIndex,
    CareWindowIndex,
    ZoneInGroupIndex,
)

from ..utils.data_loader import RESIDENTS, group_array, projection_matrix
from ..utils.indicators import Case
from ..utils.normalization import Normalization, reference_range
from .effects import CareTimeEffectModel
from .mpi import MpiModel
from .mpi_levels import MpiLevelsModel
from .normalization import NormalizationModel
from .projection import ProjectionModel
from .vulnerability import VulnerabilityModel


@define("CareEthical")
class CareEthicalModel(Model):
    """Delta MPI of a care time case (elderly, minors) for every group, on the internal zones.

    [H.1] :class:`NormalizationModel`, [H.2] :class:`CareTimeEffectModel`, [H.3]
    :class:`VulnerabilityModel`, [H.4] :class:`MpiModel`, [H.6] :class:`MpiLevelsModel`, [H.5]
    :class:`ProjectionModel`.

    Parameters
    ----------
    i_p_start_time, i_p_end_time :
        Policy window, in seconds from midnight.
    i_b_p50_postponing, i_b_p50_anticipating :
        Availability to postpone / anticipate a trip, in hours.
    i_b_p50_postponement, i_b_p50_anticipation :
        Median postponement / anticipation, in hours.
    i_e_care_start, i_e_care_end :
        Daily care windows, in hours (not used with ``fixed_overlap``).
    indicators :
        Indicators of the case in ``year`` (from :func:`indicators_index`).
    i_e_mpi_weights, i_e_vulnerability_weights, i_e_sensibility_weights :
        ``case.mpi_weights``, ``case.vulnerability_weights``, ``case.sensibility_weights``.
    i_e_k_scale :
        Overall strength of the policy effect.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`CareEthicalModel`."""

        i_p_start_time: Index
        i_p_end_time: Index
        i_b_p50_postponing: Index
        i_b_p50_anticipating: Index
        i_b_p50_postponement: Index
        i_b_p50_anticipation: Index
        i_e_care_start: CareWindowIndex
        i_e_care_end: CareWindowIndex
        indicators: Index
        i_e_mpi_weights: Index
        i_e_vulnerability_weights: Index
        i_e_sensibility_weights: Index
        i_e_k_scale: Index

    @outputs
    class Outputs:
        """Outputs of :class:`CareEthicalModel`."""

        delta_mpi: ZoneInGroupIndex
        # 1 on the zones with at least one statistical area
        covered: Index
        # MPI per area and group, without and with the policy
        baseline_mpi: AreaGroupIndex
        modified_mpi: AreaGroupIndex
        # MPI per zone, mean over its areas weighted by the crosswalk
        zone_baseline_mpi: ZoneInGroupIndex
        zone_modified_mpi: ZoneInGroupIndex
        # thresholds of the fragility levels and the level of every area and zone, without and
        # with the policy (see :class:`MpiLevelsModel`)
        fragility_thresholds: Index
        baseline_levels: AreaGroupIndex
        modified_levels: AreaGroupIndex
        zone_baseline_levels: ZoneInGroupIndex
        zone_modified_levels: ZoneInGroupIndex
        # residents per area and group in ``year``
        residents: Index
        # residents per zone and group: Σ share · residents of the area (uniform density)
        zone_residents: Index

    @expose
    class Expose:
        """Results of the sub-models of :class:`CareEthicalModel`."""

        normalized_indicators: Index
        effect: AreaGroupIndex
        overlap_factor: Index
        flexibility: Index
        median_shift_hours: Index
        vulnerability_score: AreaGroupIndex
        vulnerability: AreaGroupIndex
        modified_normalized_indicators: Index
        area_delta_mpi: AreaGroupIndex

    @config
    class Config:
        case: Case
        # Indicator columns of the case over every year (from :func:`data_loader.load_indicators`):
        # the history the techniques normalize on, and the areas of ``year``.
        data: pd.DataFrame
        year: str
        # zone, area, weight rows (from :func:`data_loader.zone_crosswalk`).
        crosswalk: pd.DataFrame
        zones: np.ndarray
        # Technique of the structural indicators.
        normalization: Normalization = reference_range
        # Years of σ of the fragility levels (see :class:`MpiLevelsModel`).
        history_years: tuple[str, str] | None = None
        # On: no care windows (elderly); the policy overlaps OVERLAP_FALLBACK of the care.
        fixed_overlap: bool = False

    def compute(self, inputs: Inputs, config: Config) -> tuple[Outputs, Expose]:
        case = config.case
        normalization = NormalizationModel(
            inputs=NormalizationModel.Inputs(indicators=inputs.indicators),
            config=NormalizationModel.Config(
                case=case, data=config.data, year=config.year, technique=config.normalization
            ),
        )
        normalized = normalization.outputs.normalized_indicators
        effect = CareTimeEffectModel(
            inputs=CareTimeEffectModel.Inputs(
                i_p_start_time=inputs.i_p_start_time,
                i_p_end_time=inputs.i_p_end_time,
                i_b_p50_postponing=inputs.i_b_p50_postponing,
                i_b_p50_anticipating=inputs.i_b_p50_anticipating,
                i_b_p50_postponement=inputs.i_b_p50_postponement,
                i_b_p50_anticipation=inputs.i_b_p50_anticipation,
                i_e_care_start=inputs.i_e_care_start,
                i_e_care_end=inputs.i_e_care_end,
            ),
            config=CareTimeEffectModel.Config(case=case, fixed_overlap=config.fixed_overlap),
        )
        vulnerability = VulnerabilityModel(
            inputs=VulnerabilityModel.Inputs(
                normalized_indicators=normalized, weights=inputs.i_e_vulnerability_weights
            ),
            config=VulnerabilityModel.Config(case=case),
        )
        mpi = MpiModel(
            inputs=MpiModel.Inputs(
                normalized_indicators=normalized,
                effect=effect.outputs.effect,
                vulnerability=vulnerability.outputs.vulnerability,
                mpi_weights=inputs.i_e_mpi_weights,
                sensibility_weights=inputs.i_e_sensibility_weights,
                k_scale=inputs.i_e_k_scale,
            ),
            config=MpiModel.Config(case=case),
        )
        rows = config.data[config.data["anno"] == config.year]
        areas = rows["codice_area_statistica"]
        residents = group_array(rows, RESIDENTS)
        share = projection_matrix(config.crosswalk, config.zones, areas.to_numpy(dtype=int))

        def project(area_values: AreaGroupIndex, name: str) -> ProjectionModel:
            return ProjectionModel(
                inputs=ProjectionModel.Inputs(area_values=area_values),
                config=ProjectionModel.Config(
                    crosswalk=config.crosswalk,
                    zones=config.zones,
                    areas=areas.to_numpy(dtype=int),
                    residents=residents,
                    name=f"{name} {case.name}",
                ),
            )

        projection = project(mpi.outputs.delta_mpi, "delta_mpi")
        zone_baseline = project(mpi.expose.baseline_mpi, "zone baseline MPI")
        zone_modified = project(mpi.expose.modified_mpi, "zone modified MPI")
        levels = MpiLevelsModel(
            inputs=MpiLevelsModel.Inputs(
                mpi_weights=inputs.i_e_mpi_weights,
                baseline_mpi=mpi.expose.baseline_mpi,
                modified_mpi=mpi.expose.modified_mpi,
                zone_baseline_mpi=zone_baseline.outputs.zone_values,
                zone_modified_mpi=zone_modified.outputs.zone_values,
            ),
            config=MpiLevelsModel.Config(
                case=case,
                data=config.data,
                year=config.year,
                technique=config.normalization,
                history_years=config.history_years,
            ),
        )
        return (
            CareEthicalModel.Outputs(
                delta_mpi=projection.outputs.zone_values,
                covered=projection.outputs.covered,
                baseline_mpi=mpi.expose.baseline_mpi,
                modified_mpi=mpi.expose.modified_mpi,
                fragility_thresholds=levels.outputs.thresholds,
                baseline_levels=levels.outputs.baseline_levels,
                modified_levels=levels.outputs.modified_levels,
                zone_baseline_levels=levels.outputs.zone_baseline_levels,
                zone_modified_levels=levels.outputs.zone_modified_levels,
                zone_baseline_mpi=zone_baseline.outputs.zone_values,
                zone_modified_mpi=zone_modified.outputs.zone_values,
                residents=ConstIndex(
                    f"residents {case.name}", residents, axes=(AREA_AXIS, *POPULATION_AXES)
                ),
                zone_residents=ConstIndex(
                    f"zone residents {case.name}",
                    np.tensordot(share, residents, axes=1),
                    axes=(ZONE_IN_AXIS, *POPULATION_AXES),
                ),
            ),
            CareEthicalModel.Expose(
                normalized_indicators=normalized,
                effect=effect.outputs.effect,
                overlap_factor=effect.expose.overlap_factor,
                flexibility=effect.expose.flexibility,
                median_shift_hours=effect.expose.median_shift_hours,
                vulnerability_score=vulnerability.expose.score,
                vulnerability=vulnerability.outputs.vulnerability,
                modified_normalized_indicators=mpi.expose.modified_normalized_indicators,
                area_delta_mpi=mpi.outputs.delta_mpi,
            ),
        )
