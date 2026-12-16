"""[H] EthicalModel: the ethical case models of the policy, and reading their results."""

from __future__ import annotations

from dataclasses import field
from enum import IntEnum

import numpy as np
import pandas as pd
from civic_digital_twins.dt_model import (
    ConstIndex,
    EvaluationResult,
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
    POPULATION,
    POPULATION_AXES,
    CareWindowIndex,
    EclIndex,
    ZoneInGroupIndex,
)

from .cases import ELDERLY, INCOME, MINORS, TICKET_INCOME
from .submodels.care_ethical_model import CareEthicalModel
from .submodels.ticket_burden_ethical_model import TicketBurdenEthicalModel, _pick
from .utils.data_loader import indicator_array
from .utils.indicators import Case
from .utils.normalization import Normalization, reference_range, reference_value


def yearly_indicators_index(case: Case, data: pd.DataFrame, year: str) -> Index:
    """Indicators of the case in ``year``; a scenario can override them (what if this area had
    more elderly living alone?)."""
    return Index(
        f"indicators {case.name}",
        indicator_array(case, data, year),
        axes=(AREA_AXIS, case.axis, *POPULATION_AXES),
    )


@define("Ethical")
class EthicalModel(Model):
    """Delta MPI of every case for every group, on the internal zones.

    [H] :class:`CareEthicalModel` for elderly and minors, :class:`TicketBurdenEthicalModel` for
    income; ``expose`` has the ``expose`` of each, by case name.

    Parameters
    ----------
    i_p_start_time, i_p_end_time :
        Policy window, in seconds from midnight.
    i_p_cost :
        Ticket cost per euro class.
    euro_class_split :
        Fleet share per euro class.
    i_b_p50_postponing, i_b_p50_anticipating :
        Availability to postpone / anticipate a trip, in hours.
    i_b_p50_postponement, i_b_p50_anticipation :
        Median postponement / anticipation, in hours.
    i_e_care_start, i_e_care_end :
        Daily care windows, in hours (minors).
    i_e_k_scale :
        Overall strength of the policy effect.
    i_e_*_weights_<case> :
        ``case.mpi_weights``, ``case.vulnerability_weights``, ``case.sensibility_weights``.
    indicators :
        case -> its indicators in ``year`` (from :func:`yearly_indicators_index`).
    i_e_forced_harm, i_e_lost_harm, i_e_max_extra_pt_time :
        Least harm of paying for lack of alternatives; harm of a lost trip; extra PT minutes at
        which a mode shift has full harm.
    behavior :
        Inputs of :class:`BehaviorEffectModel`, per group × area of origin (fragility groups);
        empty: the effects come from the policy parameters.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`EthicalModel`."""

        i_p_start_time: Index
        i_p_end_time: Index
        i_p_cost: Index
        euro_class_split: EclIndex
        i_b_p50_postponing: Index
        i_b_p50_anticipating: Index
        i_b_p50_postponement: Index
        i_b_p50_anticipation: Index
        i_e_care_start: CareWindowIndex
        i_e_care_end: CareWindowIndex
        i_e_k_scale: Index
        i_e_mpi_weights_elderly: Index
        i_e_vulnerability_weights_elderly: Index
        i_e_sensibility_weights_elderly: Index
        i_e_mpi_weights_minors: Index
        i_e_vulnerability_weights_minors: Index
        i_e_sensibility_weights_minors: Index
        i_e_mpi_weights_income: Index
        i_e_sensibility_weights_income: Index
        indicators: dict[str, Index]
        i_e_forced_harm: Index
        i_e_lost_harm: Index
        i_e_max_extra_pt_time: Index
        behavior: dict[str, Index] = field(default_factory=dict)

    @outputs
    class Outputs:
        """Outputs of :class:`EthicalModel`."""

        # case -> delta MPI
        delta_mpi: dict[str, ZoneInGroupIndex]
        # case -> 1 on the zones with at least one statistical area
        covered: dict[str, Index]

    @expose
    class Expose:
        """Results of the case models of :class:`EthicalModel`."""

        elderly: CareEthicalModel.Expose
        minors: CareEthicalModel.Expose
        income: TicketBurdenEthicalModel.Expose

    @config
    class Config:
        # case -> indicator columns over every year (from :func:`data_loader.load_indicators`)
        data: dict[str, pd.DataFrame]
        year: str
        # zone, area, weight rows (from :func:`data_loader.zone_crosswalk`).
        crosswalk: pd.DataFrame
        zones: np.ndarray
        # Technique of the structural indicators, for every case.
        normalization: Normalization = reference_range
        # Years of σ of the fragility levels: AMPI_YEARS with ampi_range (AMPI, a scale fixed in
        # time); None, the simulated year.
        history_years: tuple[str, str] | None = None

    def compute(self, inputs: Inputs, config: Config) -> tuple[Outputs, Expose]:
        def case_config(case: Case) -> dict:
            return dict(
                case=case,
                data=config.data[case.name],
                year=config.year,
                crosswalk=config.crosswalk,
                zones=config.zones,
                normalization=config.normalization,
                history_years=config.history_years,
            )

        behavior = {}
        if inputs.behavior:
            # Every case's pay harm uses the income of its cells (the income case's indicator).
            behavior = dict(
                **inputs.behavior,
                i_p_cost=inputs.i_p_cost,
                income=_pick(inputs.indicators[INCOME.name], INCOME, TICKET_INCOME.name),
                income_ref=ConstIndex(
                    "reference income",
                    reference_value(config.data[INCOME.name], TICKET_INCOME.name, config.year),
                ),
                i_b_p50_postponement=inputs.i_b_p50_postponement,
                i_b_p50_anticipation=inputs.i_b_p50_anticipation,
                i_e_forced_harm=inputs.i_e_forced_harm,
                i_e_lost_harm=inputs.i_e_lost_harm,
                i_e_max_extra_pt_time=inputs.i_e_max_extra_pt_time,
            )
        care_inputs = dict(
            i_p_start_time=inputs.i_p_start_time,
            i_p_end_time=inputs.i_p_end_time,
            i_b_p50_postponing=inputs.i_b_p50_postponing,
            i_b_p50_anticipating=inputs.i_b_p50_anticipating,
            i_b_p50_postponement=inputs.i_b_p50_postponement,
            i_b_p50_anticipation=inputs.i_b_p50_anticipation,
            i_e_care_start=inputs.i_e_care_start,
            i_e_care_end=inputs.i_e_care_end,
            i_e_k_scale=inputs.i_e_k_scale,
            behavior=behavior,
        )
        elderly = CareEthicalModel(
            inputs=CareEthicalModel.Inputs(
                **care_inputs,
                indicators=inputs.indicators[ELDERLY.name],
                i_e_mpi_weights=inputs.i_e_mpi_weights_elderly,
                i_e_vulnerability_weights=inputs.i_e_vulnerability_weights_elderly,
                i_e_sensibility_weights=inputs.i_e_sensibility_weights_elderly,
            ),
            config=CareEthicalModel.Config(**case_config(ELDERLY), fixed_overlap=True),
        )
        minors = CareEthicalModel(
            inputs=CareEthicalModel.Inputs(
                **care_inputs,
                indicators=inputs.indicators[MINORS.name],
                i_e_mpi_weights=inputs.i_e_mpi_weights_minors,
                i_e_vulnerability_weights=inputs.i_e_vulnerability_weights_minors,
                i_e_sensibility_weights=inputs.i_e_sensibility_weights_minors,
            ),
            config=CareEthicalModel.Config(**case_config(MINORS)),
        )
        income = TicketBurdenEthicalModel(
            inputs=TicketBurdenEthicalModel.Inputs(
                i_p_cost=inputs.i_p_cost,
                euro_class_split=inputs.euro_class_split,
                indicators=inputs.indicators[INCOME.name],
                i_e_mpi_weights=inputs.i_e_mpi_weights_income,
                i_e_sensibility_weights=inputs.i_e_sensibility_weights_income,
                i_e_k_scale=inputs.i_e_k_scale,
                behavior=behavior,
            ),
            config=TicketBurdenEthicalModel.Config(**case_config(INCOME)),
        )
        return (
            EthicalModel.Outputs(
                delta_mpi={
                    ELDERLY.name: elderly.outputs.delta_mpi,
                    MINORS.name: minors.outputs.delta_mpi,
                    INCOME.name: income.outputs.delta_mpi,
                },
                covered={
                    ELDERLY.name: elderly.outputs.covered,
                    MINORS.name: minors.outputs.covered,
                    INCOME.name: income.outputs.covered,
                },
            ),
            EthicalModel.Expose(elderly=elderly.expose, minors=minors.expose, income=income.expose),
        )


# ---------------------------------------------------------------------------
# Reading results
# ---------------------------------------------------------------------------


def delta_mpi_map(
    result: EvaluationResult,
    delta_mpi: ZoneInGroupIndex,
    covered: ConstIndex,
    zones,
    **group: IntEnum,
) -> dict[int, float]:
    """``{zone: delta MPI}`` for one group, on the zones ``covered`` for the group
    (``outputs.covered`` of a case model); ``zones`` are the zone ids of ``delta_mpi``, in order.

    ``group`` picks the group by axis name (``gender=Gender.FEMALE``); missing axes take the total.
    """
    mask = covered_zones(covered, **group)
    zone_values = group_values(result, delta_mpi, **group)[mask]
    return dict(zip(np.asarray(zones)[mask].tolist(), zone_values.tolist()))


def covered_zones(covered: ConstIndex, **group: IntEnum) -> np.ndarray:
    """Boolean mask of the zones ``covered`` for one group; ``group`` as in
    :func:`delta_mpi_map`."""
    group = {a.name: e.TOTAL for a, e in POPULATION.items()} | group
    position = tuple(int(group[a.name]) for a in POPULATION)
    return np.asarray(covered.concrete_default)[(slice(None), *position)] > 0


def group_values(result: EvaluationResult, index: Index, **group: IntEnum) -> np.ndarray:
    """Expected values of ``index`` for one group; ``group`` as in :func:`delta_mpi_map`."""
    group = {a.name: e.TOTAL for a, e in POPULATION.items()} | group
    return result.labeled(index).sel(**group).values


def fragility_levels(values, thresholds) -> np.ndarray:
    """Level of each MPI value, 0 (Very Low) to 4 (Very High), on the ``thresholds`` of
    :class:`MpiLevelsModel`; areas or zones alike."""
    return (np.asarray(values)[..., None] > np.asarray(thresholds)).sum(axis=-1)
