"""[H] TicketBurdenEthicalModel, the ethical case model of the ticket burden effect (income)."""

from __future__ import annotations

from dataclasses import field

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
    EclIndex,
    ZoneInGroupIndex,
)

from ..cases import TICKET_EXEMPT, TICKET_INCOME
from ..groups import group_flag
from ..utils.data_loader import RESIDENTS, group_array, projection_matrix
from ..utils.indicators import Case
from ..utils.normalization import Normalization, reference_range, reference_value
from .effects import BehaviorEffectModel, TicketBurdenEffectModel
from .mpi import MpiModel
from .mpi_levels import MpiLevelsModel
from .normalization import NormalizationModel
from .projection import ProjectionModel


def _pick(indicators: Index, case: Case, name: str) -> AreaGroupIndex:
    """The indicator ``name`` of the case, per area and group."""
    one_hot = ConstIndex(
        f"{name} on {case.axis.name}",
        np.eye(len(case.labels))[case.labels.index(name)],
        axes=(case.axis,),
    )
    return AreaGroupIndex(f"{name} {case.name}", (indicators * one_hot).sum(axis=case.axis))


@define("TicketBurdenEthical")
class TicketBurdenEthicalModel(Model):
    """Delta MPI of a ticket burden case (income) for every group, on the internal zones.

    [H.1] :class:`NormalizationModel`, [H.2] :class:`TicketBurdenEffectModel` on the income
    and exempt share, [H.4] :class:`MpiModel` with vulnerability 1, [H.6] :class:`MpiLevelsModel`,
    [H.5] :class:`ProjectionModel`.

    Parameters
    ----------
    i_p_cost :
        Ticket cost per euro class.
    euro_class_split :
        Fleet share per euro class.
    indicators :
        Indicators of the case in ``year`` (from :func:`indicators_index`).
    i_e_mpi_weights, i_e_sensibility_weights :
        ``case.mpi_weights``, ``case.sensibility_weights``.
    i_e_k_scale :
        Overall strength of the policy effect.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`TicketBurdenEthicalModel`."""

        i_p_cost: EclIndex
        euro_class_split: EclIndex
        indicators: Index
        i_e_mpi_weights: Index
        i_e_sensibility_weights: Index
        i_e_k_scale: Index
        # Inputs of BehaviorEffectModel; set = behavior effects, the effect comes from the
        # transport model
        behavior: dict[str, Index] = field(default_factory=dict)

    @outputs
    class Outputs:
        """Outputs of :class:`TicketBurdenEthicalModel`."""

        delta_mpi: ZoneInGroupIndex
        # 1 on the zones with at least one statistical area
        covered: Index

    @expose
    class Expose:
        """Results of the sub-models of :class:`TicketBurdenEthicalModel`."""

        normalized_indicators: Index
        effect: AreaGroupIndex
        burden_per_euro_class: Index
        burden: AreaGroupIndex
        baseline_mpi: AreaGroupIndex
        modified_normalized_indicators: Index
        modified_mpi: AreaGroupIndex
        area_delta_mpi: AreaGroupIndex
        fragility_thresholds: Index
        # MPI per zone, mean over its areas weighted by the crosswalk and residents
        zone_baseline_mpi: ZoneInGroupIndex
        zone_modified_mpi: ZoneInGroupIndex
        # residents per area and group in ``year``
        residents: Index
        # residents per zone and group: Σ share · residents of the area (uniform density)
        zone_residents: Index
        # Harm per trip of the behavior effects (pay, forced, time, mode, lost); empty otherwise
        harms: dict[str, Index] = field(default_factory=dict)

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

    def compute(self, inputs: Inputs, config: Config) -> tuple[Outputs, Expose]:
        case = config.case
        normalization = NormalizationModel(
            inputs=NormalizationModel.Inputs(indicators=inputs.indicators),
            config=NormalizationModel.Config(
                case=case, data=config.data, year=config.year, technique=config.normalization
            ),
        )
        normalized = normalization.outputs.normalized_indicators
        # The reference income is the total column in the simulated year.
        income_ref = reference_value(config.data, TICKET_INCOME.name, config.year)
        effect = TicketBurdenEffectModel(
            inputs=TicketBurdenEffectModel.Inputs(
                i_p_cost=inputs.i_p_cost,
                euro_class_split=inputs.euro_class_split,
                income=_pick(inputs.indicators, case, TICKET_INCOME.name),
                exempt_share=_pick(inputs.indicators, case, TICKET_EXEMPT.name),
                income_ref=ConstIndex(f"reference income {case.name}", income_ref),
            ),
            config=TicketBurdenEffectModel.Config(case=case),
        )
        # Behavior effects (fragility groups): the expected harm per trip of the case's groups.
        # The parameter effect above stays built for its expose.
        harms = {}
        if inputs.behavior:
            behavior_effect = BehaviorEffectModel(
                inputs=BehaviorEffectModel.Inputs(**inputs.behavior),
                config=BehaviorEffectModel.Config(case=case, flag=group_flag(case.name)),
            )
            parts = behavior_effect.expose
            used_effect = behavior_effect.outputs.effect
            harms = dict(
                pay=parts.pay_harm, forced=parts.forced_harm, time=parts.time_harm,
                mode=parts.mode_harm, lost=parts.lost_harm,
            )
        else:
            used_effect = effect.outputs.effect
        no_vulnerability = ConstIndex(f"no vulnerability {case.name}", 1.0)
        mpi = MpiModel(
            inputs=MpiModel.Inputs(
                normalized_indicators=normalized,
                effect=used_effect,
                vulnerability=AreaGroupIndex(
                    f"vulnerability {case.name}",
                    no_vulnerability.broadcast(AREA_AXIS, *POPULATION_AXES),
                ),
                mpi_weights=inputs.i_e_mpi_weights,
                sensibility_weights=inputs.i_e_sensibility_weights,
                k_scale=inputs.i_e_k_scale,
            ),
            config=MpiModel.Config(case=case),
        )
        levels = MpiLevelsModel(
            inputs=MpiLevelsModel.Inputs(
                mpi_weights=inputs.i_e_mpi_weights, baseline_mpi=mpi.expose.baseline_mpi
            ),
            config=MpiLevelsModel.Config(
                case=case,
                data=config.data,
                year=config.year,
                technique=config.normalization,
                history_years=config.history_years,
            ),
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
        return (
            TicketBurdenEthicalModel.Outputs(
                delta_mpi=projection.outputs.zone_values, covered=projection.outputs.covered
            ),
            TicketBurdenEthicalModel.Expose(
                normalized_indicators=normalized,
                effect=used_effect,
                burden_per_euro_class=effect.expose.burden_per_euro_class,
                burden=effect.expose.burden,
                baseline_mpi=mpi.expose.baseline_mpi,
                modified_normalized_indicators=mpi.expose.modified_normalized_indicators,
                modified_mpi=mpi.expose.modified_mpi,
                area_delta_mpi=mpi.outputs.delta_mpi,
                fragility_thresholds=levels.outputs.thresholds,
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
                harms=harms,
            ),
        )
