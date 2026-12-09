"""[H] EthicalModel: the ethical case models of the policy, and reading their results."""

from __future__ import annotations

from dataclasses import fields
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
    AreaGroupIndex,
    CareWindowIndex,
    EclIndex,
    ZoneInGroupIndex,
)

from .cases import ELDERLY, INCOME, MINORS
from .submodels.care_ethical_model import CareEthicalModel
from .submodels.ticket_burden_ethical_model import TicketBurdenEthicalModel
from .utils.data_loader import indicator_array
from .utils.indicators import Case
from .utils.normalization import Normalization, reference_range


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

    @outputs
    class Outputs:
        """Outputs of :class:`EthicalModel`."""

        # case -> delta MPI
        delta_mpi: dict[str, ZoneInGroupIndex]
        # case -> 1 on the zones with at least one statistical area
        covered: dict[str, Index]
        # case -> the same output of the case model (see :class:`CareEthicalModel`)
        baseline_mpi: dict[str, AreaGroupIndex]
        modified_mpi: dict[str, AreaGroupIndex]
        zone_baseline_mpi: dict[str, ZoneInGroupIndex]
        zone_modified_mpi: dict[str, ZoneInGroupIndex]
        fragility_thresholds: dict[str, Index]
        residents: dict[str, Index]
        zone_residents: dict[str, Index]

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
            ),
            config=TicketBurdenEthicalModel.Config(**case_config(INCOME)),
        )
        cases = {ELDERLY.name: elderly, MINORS.name: minors, INCOME.name: income}
        return (
            EthicalModel.Outputs(**{
                field: {name: getattr(model.outputs, field) for name, model in cases.items()}
                for field in (f.name for f in fields(EthicalModel.Outputs))
            }),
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
