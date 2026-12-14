"""Modular BDT mobility model — v0.8.0 dataclass I/O API.

This module uses the
:class:`~civic_digital_twins.dt_model.Model` dataclass I/O contract and
:class:`~civic_digital_twins.dt_model.ModelVariant` for the four variant axes:

* ``DECISION_STRATEGY``  → :class:`ModelVariant` at :class:`BehaviorModel`
* ``MODAL_SHIFT_OPTION`` → :class:`ModelVariant` at :class:`ModalShiftModel`
  (owned inside :class:`BehaviorModel`)
* ``TIME_SHIFT_STRATEGY``→ :class:`ModelVariant` at :class:`ShiftFormula`
  (owned inside :class:`TimeShiftModel` and :class:`AreaModifiedFlowsModel`)
* ``POLICY``             → :class:`ModelVariant` at :class:`ModifiedFlowsModel`
  and :class:`RevenueModel`; also a plain ``str`` constructor arg to
  :class:`BehaviorModel` for the ``I_fraction_p_anticipating`` formula difference

``I_B_starting_modified_factor`` is intentionally omitted: under
``cordon-based`` policy ``modified_starting`` is simply ``ts_starting``
(identity), which is the degenerate case of the factor being zero.

Hierarchy
---------
::

    MobilityModel
    ├── [A] BaseFlowsModel
    ├── [B] BaseZonalFlowsModel
    ├── [C] PolicyWindowModel
    ├── [V.2] BehaviorModel                  ← ModelVariant(decision_strategy), over fragility groups
    │         └── [V.1] ModalShiftModel      ← ModelVariant(modal_shift_option)
    ├── [D] TimeShiftModel
    │         └── [V.3] ShiftFormula         ← ModelVariant(time_shift_strategy)
    ├── [V.4] ModifiedFlowsModel             ← ModelVariant(policy)
    │         └── [V.3] ShiftFormula (area)  ← ModelVariant(time_shift_strategy)
    ├── [V.5] RevenueModel                   ← ModelVariant(policy)
    ├── [E] TrafficModel
    ├── [F] ModifiedZonalFlowsModel
    ├── [G] EmissionsModel
    └── [H] EthicalModel
              └── CareEthicalModel (elderly, minors) | TicketBurdenEthicalModel (income), over gender × citizenship:
                        ├── [H.1] NormalizationModel   technique from the case model's config
                        ├── [H.2] CareTimeEffectModel | TicketBurdenEffectModel   (fragility_groups off)
                        │         BehaviorEffectModel                             (fragility_groups on:
                        │         harm per trip of the case's groups, per area of origin)
                        ├── [H.3] VulnerabilityModel   (care cases)
                        ├── [H.4] MpiModel             baseline, modified by the policy, ΔMPI
                        ├── [H.6] MpiLevelsModel       thresholds of the fragility levels
                        └── [H.5] ProjectionModel      areas → ZOI zones, mean over residents

With ``fragility_groups``, ``_area_outcomes`` and ``_ethics_behavior_by_area`` feed [H] from [V.2].
"""

# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from dataclasses import field
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

from civic_digital_twins.dt_model.engine.frontend import graph
from civic_digital_twins.dt_model import (
    DistributionEnsemble,
    Index, TimeseriesIndex, DistributionIndex, ConstIndex, ConstTimeseriesIndex,
    Model, Scenario, ModelVariant, Evaluation, EvaluationResult,
    define, inputs, outputs, expose, config,
    NumpyBackend,
)
from bdt_mobility.modules.ethics.model import (
    CASES,
    GROUP_CASES,
    GROUP_LABELS,
    NON_FRAGILE_WEIGHTS,
    INCOME,
    EthicalModel,
    area_origin_shares,
    cell_probabilities,
    group_flag,
    driver_group_weights,
    zone_group_weights,
    group_shares,
    load_indicators,
    yearly_indicators_index,
    zone_crosswalk,
)

from bdt_mobility.utils import data_reader
from bdt_mobility.utils import constants
from bdt_mobility.utils.timing import timed
from bdt_mobility.utils.config import logging, logging_level

from bdt_mobility.utils.paths import PathRegistry

from bdt_mobility.modules.transport.model import (
    ts_solve, ts_b_choose, ts_anticipate, ts_postpone,
    zone_flows_df_to_mat,
    BaseFlowsModel, BaseZonalFlowsModel,
    PolicyWindowModel,
    ParallelBehaviorModel, SequentialBehaviorModel,
    TimeShiftModel,
    CordonModifiedFlowsModel, AreaModifiedFlowsModel,
    AreaRevenueModel, CordonRevenueModel,
    TrafficModel, ModifiedZonalFlowsModel, EmissionsModel,
)

from bdt_mobility.model.config_vars import behavioral_params, policy_params, config_params, ethical_params, ETHICAL_YEAR
from bdt_mobility.model.axis import (
    AREA_AXIS,
    CareWindowIndex,
    ECL_AXIS,
    EclIndex,
    FRAGILITY_GROUP_AXIS,
    FragilityGroupIndex,
    ZoneInGroupIndex,
    ZONE_PT_AXIS,
    ZonePtIndex,
    ZoneInTimeseriesIndex,
    TIME_AXIS,
)


def _group_totals(
    inputs: Any, ts: Any, policy: str, behavior: Any, time_shift: Any, exempted: Any
) -> dict[str, FragilityGroupIndex]:
    """KPI totals per fragility group; they sum to the aggregates. ``exempted`` may be per group."""
    fractions = behavior.outputs
    in_window = (ts >= inputs.i_p_start_time) & (ts <= inputs.i_p_end_time)
    inflow = inputs.group_weights * inputs.ts_inflow
    # Area-based also tolls the vehicles starting inside, split like the inflow
    tolled = inputs.group_weights * (inputs.ts_inflow + inputs.ts_starting) if policy == "area-based" else inflow

    def share(fraction_group, total):
        # Group share of the vehicles choosing to shift; exact for the flexible shift (linear in the total)
        return graph.piecewise(((fraction_group * inflow).sum(axis=TIME_AXIS) / total, total > 0), (0.0, True))

    outs = time_shift.outputs
    share_anticipating = share(fractions.fraction_anticipating_group, outs.total_anticipating)
    share_postponing = share(fractions.fraction_postponing_group, outs.total_postponing)
    number_time_shifted = outs.number_anticipated * share_anticipating + outs.number_postponed * share_postponing
    modified_inflow = graph.piecewise(
        ((exempted + fractions.fraction_rigid_group) * inflow, in_window),
        (inflow + number_time_shifted, True),
    )
    paying = graph.piecewise((fractions.fraction_rigid_group * tolled, in_window), (0.0, True))
    # Paying among the inflow only, comparable with lost and shifted
    paying_inflow = graph.piecewise((fractions.fraction_rigid_group * inflow, in_window), (0.0, True))
    paid = graph.piecewise(
        ((inputs.i_p_cost * fractions.fraction_rigid_euro_class_group).sum(axis=ECL_AXIS) * tolled, in_window),
        (0.0, True),
    )
    return dict(
        total_base_inflow_group=FragilityGroupIndex("total base inflow per group", inflow.sum(axis=TIME_AXIS)),
        total_modified_inflow_group=FragilityGroupIndex(
            "total modified inflow per group", modified_inflow.sum(axis=TIME_AXIS)
        ),
        total_mode_shifted_group=FragilityGroupIndex(
            "total mode shifted per group", (fractions.fraction_mode_shifted_group * inflow).sum(axis=TIME_AXIS)
        ),
        total_time_shifted_group=FragilityGroupIndex(
            "total time shifted per group",
            outs.total_anticipated * share_anticipating + outs.total_postponed * share_postponing,
        ),
        total_lost_group=FragilityGroupIndex(
            "total lost per group", (fractions.fraction_lost_group * inflow).sum(axis=TIME_AXIS)
        ),
        total_paying_group=FragilityGroupIndex("total paying per group", paying.sum(axis=TIME_AXIS)),
        total_paying_inflow_group=FragilityGroupIndex(
            "total paying inflow per group", paying_inflow.sum(axis=TIME_AXIS)
        ),
        total_paid_group=FragilityGroupIndex("total paid fees per group", paid.sum(axis=TIME_AXIS)),
    )


def _ethics_behavior(
    inputs: Any, ts: Any, behavior: Any, totals: dict[str, FragilityGroupIndex]
) -> dict[str, Index]:
    """City-wide share of each group's daily inflow per outcome; base of the per-area inputs."""
    fractions = behavior.outputs
    in_window = (ts >= inputs.i_p_start_time) & (ts <= inputs.i_p_end_time)
    inflow = inputs.group_weights * inputs.ts_inflow
    base = totals["total_base_inflow_group"]
    divisor = graph.where(base > 0.0, base, 1.0)
    return dict(
        group_drivers=base,
        paid_share_euro_class=Index(
            "paid share per group and euro level",
            graph.piecewise(
                (fractions.fraction_rigid_euro_class_group * inflow, in_window), (0.0, True)
            ).sum(axis=TIME_AXIS) / divisor,
            axes=(FRAGILITY_GROUP_AXIS, ECL_AXIS),
        ),
        time_shifted_share=FragilityGroupIndex(
            "time shifted share per group", totals["total_time_shifted_group"] / divisor
        ),
        mode_shifted_share_zone=Index(
            "mode shifted share per group and pt zone",
            (fractions.fraction_mode_shifted_zone * inputs.group_zone_proportions * inflow)
            .sum(axis=TIME_AXIS) / divisor,
            axes=(FRAGILITY_GROUP_AXIS, ZONE_PT_AXIS),
        ),
        lost_share=FragilityGroupIndex("lost share per group", totals["total_lost_group"] / divisor),
        exposure=ConstIndex("no exposure scaling", 1.0),
        pt_extra_minutes=_pt_extra_minutes(inputs),
    )


def _ethics_behavior_by_area(
    city: dict[str, Index], outcomes: dict[str, Index], areas: pd.DataFrame
) -> dict[str, Index]:
    """Inputs of :class:`BehaviorEffectModel` per area of origin, scaled by ``min(1, e_a / median e)``.

    ``e_a``: trips into the ZOI per resident; the payers' euro-class mix stays city-wide.
    """
    paid_ecl = city["paid_share_euro_class"]
    paid = paid_ecl.sum(axis=ECL_AXIS)
    mix = graph.where(paid > 0.0, paid_ecl / graph.where(paid > 0.0, paid, 1.0), 0.0)
    per_resident = areas["sent_per_resident"].to_numpy(dtype=float)
    reached = per_resident > 0
    scale = np.minimum(1.0, per_resident / np.median(per_resident[reached])) if reached.any() else per_resident
    return dict(
        city,
        group_drivers=ConstIndex(
            "group make-up per area",
            areas[list(GROUP_LABELS)].to_numpy(dtype=float).T,
            axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS),
        ),
        paid_share_euro_class=Index(
            "paid share per group, area and euro level",
            outcomes["paid_share"] * mix,
            axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS, ECL_AXIS),
        ),
        time_shifted_share=outcomes["time_shifted_share"],
        mode_shifted_share_zone=outcomes["mode_shifted_share_zone"],
        lost_share=outcomes["lost_share"],
        exposure=ConstIndex("exposure scale per area", scale, axes=(AREA_AXIS,)),
    )


def _pt_extra_minutes(inputs: Any) -> ZonePtIndex:
    # pt_avg_time_diff = car minus PT duration, negative where PT is slower
    return ZonePtIndex("extra minutes of pt over car", -inputs.pt_avg_time_diff)


def _area_outcomes(
    inputs: Any, ts: Any, behavior: Any, totals: dict[str, FragilityGroupIndex],
    area_origins: pd.DataFrame, areas: pd.DataFrame,
) -> dict[str, Index]:
    """Per group and statistical area, the outcome shares of its trips into the ZOI.

    Each area averages its origin zones, weighted by the drivers it sends; areas sending none get 0.
    """
    fractions, zone = behavior.outputs, behavior.expose
    in_window = (ts >= inputs.i_p_start_time) & (ts <= inputs.i_p_end_time)
    daily = inputs.ts_inflow.sum(axis=TIME_AXIS)
    flows = area_origins.to_numpy(dtype=float)
    sent = flows.sum(axis=1)
    origin = ConstIndex(
        "origin zones of each area's drivers",
        np.divide(flows, sent[:, None], out=np.zeros_like(flows), where=sent[:, None] > 0),
        axes=(AREA_AXIS, ZONE_PT_AXIS),
    )

    # Weight of each time step in the daily inflow, 0 outside the policy window: one time vector,
    # so each outcome below builds a single group × zone × time product (keeps memory down)
    weight = graph.piecewise((inputs.ts_inflow, in_window), (0.0, True)) / daily

    def by_zone(fraction_zone):
        # Group × zone share of the daily inflow
        return (fraction_zone * weight).sum(axis=TIME_AXIS)

    def by_area(name, group_zone):
        return Index(name, (origin * group_zone).sum(axis=ZONE_PT_AXIS), axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS))

    mode_zone = by_zone(fractions.fraction_mode_shifted_zone)
    mode_shifted = by_area("mode shifted share per area and group", mode_zone)
    mode_shifted_zone = Index(
        "mode shifted share per group, area and pt zone",
        origin * mode_zone,
        axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS, ZONE_PT_AXIS),
    )
    # pt_avg_time_diff = car minus PT duration, negative where PT is slower
    mode_minutes = by_area("mode shifted minutes per area and group", mode_zone * -inputs.pt_avg_time_diff)
    paying = totals["total_paying_group"]
    fee = graph.piecewise((totals["total_paid_group"] / paying, paying > 0), (0.0, True))
    every_area = ConstIndex("every area", np.ones(len(area_origins)), axes=(AREA_AXIS,))
    return dict(
        paid_share=by_area("paid share per area and group", by_zone(zone.fraction_rigid_zone)),
        lost_share=by_area("lost share per area and group", by_zone(zone.fraction_lost_zone)),
        time_shifted_share=by_area(
            "time shifted share per area and group",
            by_zone(zone.fraction_anticipating_zone) + by_zone(zone.fraction_postponing_zone),
        ),
        mode_shifted_share=mode_shifted,
        mode_shifted_share_zone=mode_shifted_zone,
        extra_pt_time=Index(
            "extra pt minutes per mode shifted trip, per area and group",
            graph.piecewise((mode_minutes / mode_shifted, mode_shifted > 0), (0.0, True)),
            axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS),
        ),
        fee_paid=Index(
            "fee per paying trip, per area and group", every_area * fee, axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS)
        ),
        exposure=Index(
            "trips into the zoi per resident, per area",
            daily * ConstIndex("drivers sent per resident", areas["sent_per_resident"].to_numpy(), axes=(AREA_AXIS,)),
            axes=(AREA_AXIS,),
        ),
    )


def _group_zone_proportions(pt_zone_proportions: ZonePtIndex, config: Any) -> Index:
    """Each group's origin distribution ``q_go = p_o w_g|o / Σ_o p_o w_g|o``;
    ``pt_zone_proportions`` itself without ``fragility_groups``."""
    if config.zone_group_weights is None:
        return pt_zone_proportions
    joint = pt_zone_proportions.concrete_default[:, None] * config.zone_group_weights
    return Index(
        "share of each group's drivers per pt zone",
        (joint / joint.sum(axis=0)).T,
        axes=(FRAGILITY_GROUP_AXIS, ZONE_PT_AXIS),
    )


def _origin_group_weights(
    aree_gdf: pd.DataFrame, zone_od_starting: pd.DataFrame, pt_zones
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, pd.DataFrame]:
    """Group weights of the drivers, per origin zone, the areas' share of each zone's flow and per-area data."""
    # Zone parts (one row per side of the ZOI border) keyed by the simulation zone index
    parts = aree_gdf[["index", "id_zone", "type_zoi"]]
    surface = pd.Series(aree_gdf.to_crs(constants.CRS_PROJECTED).area.to_numpy(), index=aree_gdf["index"].to_numpy())
    crosswalk = []
    for side, path in (("inside", PathRegistry.MAP_AS_ZONEPUMS), ("outside", PathRegistry.MAP_AS_ZONEPUMS_OUTSIDE)):
        if not path.exists():
            raise FileNotFoundError(
                f"{path} missing: run ethics extraction step 02, or set fragility_groups to False"
            )
        df = gpd.read_parquet(path)
        df = df.assign(type_zoi=side, overlap=df.area)
        crosswalk.append(df.merge(parts, on=["id_zone", "type_zoi"])[["index", "codice_area_statistica", "perc_area_intersect", "overlap"]])
    crosswalk = pd.concat(crosswalk).rename(
        columns={"index": "zone", "codice_area_statistica": "area", "perc_area_intersect": "weight"}
    )
    origins = zone_od_starting.loc[zone_od_starting["index"].isin(pt_zones), ["index", "flow"]].rename(columns={"index": "zone"})
    origins["flow"] = origins["flow"].fillna(0.0)
    origins["covered"] = (crosswalk.groupby("zone")["overlap"].sum() / surface).reindex(origins["zone"]).fillna(0.0).to_numpy()

    shares = group_shares(str(ETHICAL_YEAR))
    weights, coverage = driver_group_weights(shares, crosswalk, origins)
    logging.info(f"Group weights: {coverage:.1%} of the origin flow described by area data, the rest city-wide")
    codes = shares["codice_area_statistica"].to_numpy()
    area_origins = pd.DataFrame(
        area_origin_shares(shares, crosswalk, origins), index=codes, columns=origins["zone"].to_numpy()
    )
    residents = shares["residenti"].to_numpy(dtype=float)
    areas = pd.DataFrame(cell_probabilities(shares), index=codes, columns=list(GROUP_LABELS)).assign(
        residenti=residents, sent_per_resident=area_origins.sum(axis=1).to_numpy() / residents
    )
    return weights, zone_group_weights(shares, crosswalk, origins)[0], area_origins, areas


# ---------------------------------------------------------------------------
# Root — MobilityModel
# ---------------------------------------------------------------------------


@define("MobilityModel")
class MobilityModel(Model):
    """Root model for the ZOI mobility scenario.

    Composes all sub-models and exposes the final KPI outputs.

    Parameters
    ----------
    policy :
        ``"cordon-based"`` (default) or ``"area-based"``.
    decision_strategy :
        ``"parallel"`` (default) or ``"sequential"``.
    time_shift_strategy :
        ``"flexible"`` (default) or ``"fixed"``.
    modal_shift_option :
        ``"no"``, ``"lpt"`` (default), ``"active"``, or ``"lpt+active"``.

    Sub-models and parameters are accessible as named attributes::

        m = MobilityModel()
        m.base_flows.outputs.ts_inflow
        m.behavior.outputs.fraction_rigid
        m.time_shift.outputs.number_time_shifted
        m.modified_flows.outputs.modified_flows
        m.zone_downscaling.outputs.modified_traffic_zone
        m.emissions.outputs.total_modified_emissions

    Policy parameters (``I_P_*``) and behavioural parameters (``I_B_*``) are
    aliased directly on the model instance::

        m.I_P_start_time
        m.I_P_end_time
        m.I_P_cost          # list[Index], one per euro class (dashboard view)
        m.I_P_fraction_exempted
        m.I_P_pt_frequency_modification
        m.I_P_pt_capillarity_modification
        m.I_P_pt_cost_modification
        m.I_P_pt_time_modification
        m.I_B_p50_cost
        m.I_B_p50_anticipating
        m.I_B_p50_postponing
        m.I_B_p50_anticipation
        m.I_B_p50_postponement
        m.I_B_pt_capillarity
        m.I_B_pt_frequency
        m.I_B_pt_cost
        m.I_B_pt_time
    """

    @inputs
    class Inputs:
        """Parameters and abstract indices as inputs"""

        i_p_start_time: Index
        i_p_end_time: Index
        i_p_cost: EclIndex
        i_p_fraction_exempted: Index
        i_p_low_income_exempted: Index
        i_p_pt_frequency_modification: Index
        i_p_pt_capillarity_modification: Index
        i_p_pt_cost_modification: Index
        i_p_pt_time_modification: Index

        i_b_p50_cost: DistributionIndex
        i_b_p50_anticipating: Index
        i_b_p50_postponing: Index
        i_b_p50_anticipation: Index
        i_b_p50_postponement: Index
        i_b_pt_capillarity: Index
        i_b_pt_frequency: Index
        i_b_pt_cost: Index
        i_b_pt_time: Index
        i_b_income_elasticity: Index
        i_b_cost_multiplier_minors: Index
        i_b_cost_multiplier_elderly: Index
        i_b_unskippable_income: Index
        i_b_unskippable_minors: Index
        i_b_unskippable_elderly: Index
        i_b_unmovable_income: Index
        i_b_unmovable_minors: Index
        i_b_unmovable_elderly: Index

        ts_inflow: TimeseriesIndex
        ts_starting: TimeseriesIndex
        euro_class_emission: EclIndex
        euro_class_split: EclIndex

        i_e_k_scale: Index
        i_e_care_start: CareWindowIndex
        i_e_care_end: CareWindowIndex
        # Case weights, over the case's indicator axis
        i_e_mpi_weights_elderly: Index
        i_e_vulnerability_weights_elderly: Index
        i_e_sensibility_weights_elderly: Index
        i_e_mpi_weights_minors: Index
        i_e_vulnerability_weights_minors: Index
        i_e_sensibility_weights_minors: Index
        i_e_mpi_weights_income: Index
        i_e_sensibility_weights_income: Index
        i_e_lost_harm: Index
        i_e_max_extra_pt_time: Index
        pt_zone_proportions: ZonePtIndex
        # Each group's share of its drivers from each PT zone; pt_zone_proportions itself when the
        # groups share one origin distribution (fragility_groups off)
        group_zone_proportions: Index
        pt_capillarity: ZonePtIndex
        pt_frequency: ZonePtIndex
        pt_avg_cost: ZonePtIndex
        pt_avg_time_diff: ZonePtIndex
        group_weights: FragilityGroupIndex
        i_b_income_ratio: Index
        # case -> its indicators in ETHICAL_YEAR; empty without `enable_ethics`
        ethical_indicators: dict[str, Index] = field(default_factory=dict)


    @outputs
    class Outputs:
        """KPI outputs of :class:`MobilityModel`."""

        total_base_inflow: Index
        total_modified_inflow: Index
        total_traffic: Index
        total_modified_traffic: Index
        total_mode_shifted: Index
        total_time_shifted: Index
        total_lost: Index
        total_paying: Index
        modified_avg_cost: Index
        total_paid: Index
        total_emissions: Index
        total_modified_emissions: Index
        total_base_inflow_group: FragilityGroupIndex
        total_modified_inflow_group: FragilityGroupIndex
        total_mode_shifted_group: FragilityGroupIndex
        total_time_shifted_group: FragilityGroupIndex
        total_lost_group: FragilityGroupIndex
        total_paying_group: FragilityGroupIndex
        total_paying_inflow_group: FragilityGroupIndex
        total_paid_group: FragilityGroupIndex

    @expose
    class Expose:
        """All sub-model indexes, collected so the engine reaches every node."""

        modified_inflow: TimeseriesIndex
        modified_inflow_zone: ZoneInTimeseriesIndex
        traffic: TimeseriesIndex
        traffic_zone: ZoneInTimeseriesIndex
        modified_traffic: TimeseriesIndex
        modified_traffic_zone: ZoneInTimeseriesIndex
        emissions: TimeseriesIndex
        emissions_zone: ZoneInTimeseriesIndex
        modified_emissions:  TimeseriesIndex
        modified_emissions_zone: ZoneInTimeseriesIndex
        ts_inflow: TimeseriesIndex
        ts_starting: TimeseriesIndex
        ts_inflow_zone_from_inside: ZoneInTimeseriesIndex
        ts_inflow_zone_from_outside: ZoneInTimeseriesIndex
        ts_inflow_zone: ZoneInTimeseriesIndex
        ts_traffic_zone: ZoneInTimeseriesIndex
        # case -> delta MPI; empty without `enable_ethics`
        ethical_delta_mpi: dict[str, ZoneInGroupIndex] = field(default_factory=dict)
        # name -> per (group ×) area outcome; empty without `fragility_groups`
        area_outcomes: dict[str, Index] = field(default_factory=dict)

    @config
    class Config:
        policy: str
        decision_strategy: str
        time_shift_strategy: str
        modal_shift_option: str
        enable_ethics: bool
        fragility_groups: bool

        all_zones: list[int]
        in_zones: list[int]
        out_zones: list[int]
        pt_zones: list[int]

        zone_ifi: np.ndarray
        zone_ifo: np.ndarray
        zone_t: np.ndarray
        zone_od_starting: pd.DataFrame
        pt_metrics_df: pd.DataFrame
        ethical_crosswalk: pd.DataFrame | None
        # case -> indicator columns over every year, one row per (area, year)
        ethical_data: dict[str, pd.DataFrame] | None
        # weight per fragility group; all on non-fragile when fragility_groups is off
        group_weights: np.ndarray
        # (origin zones, groups) in the order of pt_zone_proportions; None without fragility_groups
        zone_group_weights: np.ndarray | None
        # Areas' share of each origin zone's flow (area codes × pt zones); None without fragility_groups
        area_origins: pd.DataFrame | None
        # Per area: residenti, sent_per_resident, group make-up (GROUP_LABELS); None without fragility_groups
        areas: pd.DataFrame | None

    @classmethod
    def default_config(
        cls,
        config_params: dict,
    ) -> MobilityModel.Config:

        # Spatial data
        gdf_zoi = data_reader.ZOI_shape(PathRegistry.ZOI_BORDER)

        aree_gdf_inside_raw, aree_gdf_outside_raw = data_reader.AOI_shapes(
            PathRegistry.OD_SHAPE_ZONE,
            aoi_type="od", df_around=gdf_zoi, return_type="both"
        )

        aree_gdf_inside_raw["id_zone"] = aree_gdf_inside_raw["id_zone"].astype(int)
        aree_gdf_inside_raw["type_zoi"] = "inside"
        aree_gdf_outside_raw["id_zone"] = aree_gdf_outside_raw["id_zone"].astype(int)
        aree_gdf_outside_raw["type_zoi"] = "outside"
        aree_gdf_inside_raw = aree_gdf_inside_raw.to_crs(constants.CRS_LATLONG)
        aree_gdf_outside_raw = aree_gdf_outside_raw.to_crs(constants.CRS_LATLONG)
        aree_gdf = pd.concat([aree_gdf_inside_raw, aree_gdf_outside_raw], axis=0)
        aree_gdf = aree_gdf.reset_index(drop=True).reset_index().sort_values(by="index")
        aree_gdf_inside = aree_gdf[aree_gdf["type_zoi"] == "inside"]

        in_zones = np.array(aree_gdf.loc[aree_gdf["type_zoi"] == "inside", "index"].unique())
        out_zones = np.array(aree_gdf.loc[aree_gdf["type_zoi"] == "outside", "index"].unique())
        all_zones = np.concatenate([in_zones, out_zones])

        pt_zones = all_zones if config_params["policy"] == "area-based" else out_zones

        # Zonal vehicular TS flows
        zone_io_df = pd.read_parquet(PathRegistry.INFLOW_PER_ZONE_SIM_PROCESSED)
        assert set(zone_io_df["index"].unique()) == set(in_zones), \
            f"Mismatch found in indices: {set(zone_io_df['index'].unique()) ^ set(in_zones)}"
        zone_ifo = zone_flows_df_to_mat(zone_io_df, zones=in_zones, flow_col="inflow_from_outside_mean")
        zone_ifi = zone_flows_df_to_mat(zone_io_df, zones=in_zones, flow_col="inflow_from_inside_mean")

        zone_traffic_df = pd.read_parquet(PathRegistry.TRAFFIC_PER_ZONE_SIM_PROCESSED)
        assert set(zone_traffic_df["index"].unique()) == set(in_zones), \
            f"Mismatch found in indices: {set(zone_traffic_df['index'].unique()) ^ set(in_zones)}"
        zone_t = zone_flows_df_to_mat(zone_traffic_df, zones=in_zones, flow_col="traffic_in_zone_mean")

        # Zonal total outflows for zone proportions
        zone_od_starting = pd.read_parquet(PathRegistry.TOTAL_STARTS_FROM_OD)
        zone_od_starting = pd.merge(
            zone_od_starting,
            aree_gdf[["index", "id_zone", "type_zoi"]],
            left_on=["from", "type_zoi_from"],
            right_on=["id_zone", "type_zoi"],
            how="right",
        ).sort_values("index")
        assert set(zone_od_starting["index"].unique()) == set(all_zones), \
            f"Mismatch found in indices: {set(zone_od_starting['index'].unique()) ^ set(all_zones)}"

        pt_metrics_df = pd.read_parquet(PathRegistry.PT_METRICS_PER_ZONE)
        pt_metrics_df = pd.merge(
            pt_metrics_df,
            aree_gdf[["index", "type_zoi", "id_zone"]],
            left_on=["zone_id", "type_zoi"],
            right_on=["id_zone", "type_zoi"],
            how="left",
        ).sort_values("index")
        pt_metrics_df = pt_metrics_df.loc[pt_metrics_df["index"].isin(pt_zones)]
        assert set(pt_metrics_df["index"].unique()) == set(pt_zones), \
            f"Mismatch found in indices: {set(pt_metrics_df['index'].unique()) ^ set(pt_zones)}"

        ethical_crosswalk = ethical_data = None
        if config_params["enable_ethics"]:
            crosswalk_df = pd.read_parquet(PathRegistry.MAP_AS_ZONEPUMS)
            crosswalk_df = crosswalk_df[crosswalk_df["id_zone"].isin(aree_gdf_inside["id_zone"].unique())]
            ethical_crosswalk = zone_crosswalk(crosswalk_df, aree_gdf_inside)
            ethical_data = {name: load_indicators(case) for name, case in CASES.items()}
            areas = {
                tuple(df.loc[df["anno"] == str(ETHICAL_YEAR), "codice_area_statistica"])
                for df in ethical_data.values()
            }
            assert len(areas) == 1, f"The ethical cases cover different areas in {ETHICAL_YEAR}"

        zone_group_weights_ = area_origins = areas = None
        if config_params["fragility_groups"]:
            group_weights, zone_group_weights_, area_origins, areas = _origin_group_weights(
                aree_gdf, zone_od_starting, pt_zones
            )
            if ethical_data is not None:
                income = ethical_data[INCOME.name]
                ethics_areas = income.loc[income["anno"] == str(ETHICAL_YEAR), "codice_area_statistica"]
                assert list(ethics_areas) == list(areas.index), "Group areas differ from the ethical areas"
        else:
            group_weights = NON_FRAGILE_WEIGHTS

        return MobilityModel.Config(
            **config_params,
            all_zones=all_zones,
            in_zones=in_zones,
            out_zones=out_zones,
            pt_zones=pt_zones,
            zone_ifo=zone_ifo,
            zone_ifi=zone_ifi,
            zone_t=zone_t,
            zone_od_starting=zone_od_starting,
            pt_metrics_df=pt_metrics_df,
            ethical_crosswalk=ethical_crosswalk,
            ethical_data=ethical_data,
            group_weights=group_weights,
            zone_group_weights=zone_group_weights_,
            area_origins=area_origins,
            areas=areas,
        )

    @classmethod
    def default_inputs(
        cls,
        config: MobilityModel.Config,
        policy_params: dict,
        behavioral_params: dict,
        ethical_params: dict = ethical_params,
    ) -> MobilityModel.Inputs:
        """Return the reference-scenario inputs as an :class:`~.Inputs` instance."""
    
        # Vehicular TS flows
        vehicle_inflow = pd.read_parquet(PathRegistry.INFLOW_ESTIMATED)["Weekday"].to_numpy()
        ts_inflow = TimeseriesIndex("base inflow", vehicle_inflow)
        vehicle_starting = pd.read_parquet(PathRegistry.STARTING_ESTIMATED)["Weekday"].to_numpy()
        ts_starting = TimeseriesIndex("base starting", vehicle_starting)

        # Euro class split
        euro_counts = pd.read_parquet(PathRegistry.EURO_CLASS_SPLIT_PARQUET).sort_values(by="euro_level")
        assert euro_counts["euro_level"].nunique() == 7, f"Expected 7 unique values in `euro_counts`, but got {euro_counts['euro_level'].nunique()}"
        euro_class_split = EclIndex(
            "split euro levels",
            np.array(euro_counts["prop"])
        )
        
        # Euro class emissions
        euro_emissions = pd.read_parquet(PathRegistry.EURO_CLASS_EMISSIONS_PARQUET).sort_values(by="euro_level")
        euro_emissions = euro_emissions.loc[euro_emissions["euro_level"].isin(euro_counts["euro_level"].unique())]
        assert euro_emissions["euro_level"].nunique() == 7, f"Expected 7 unique values in `euro_emissions`, but got {euro_emissions['euro_level'].nunique()}"
        euro_class_emission = EclIndex(
            "emissions euro levels",
            np.array(euro_emissions["emission"])
        )

        # Pt zone proportions
        _total = sum(config.zone_od_starting[config.zone_od_starting['index'].isin(config.pt_zones)]['flow'].values)
        pt_zone_proportions = ZonePtIndex(
            "proportion of pt zone in total inflow",
            np.array( config.zone_od_starting[config.zone_od_starting['index'].isin(config.pt_zones)]['flow'].values / _total)
        )

        # PT metrics — select the right zone set per policy
        pt_capillarity = ZonePtIndex(
            "capillarity of pt zones",
            np.array(config.pt_metrics_df["capillarity"])
        ) 
        pt_frequency = ZonePtIndex(
            "frequency of pt zones",
            np.array(config.pt_metrics_df["frequency"])
        ) 
        pt_avg_cost = ZonePtIndex(
            "average cost of pt zones",
            np.array(config.pt_metrics_df["cost_euro"])
        )
        pt_avg_time_diff = ZonePtIndex(
            "average time difference of pt zones",
            np.array(config.pt_metrics_df["duration_seconds_diff_mean"])/60
        )

        return MobilityModel.Inputs(
            **policy_params,
            **behavioral_params,
            ts_inflow=ts_inflow,
            ts_starting=ts_starting,
            euro_class_split=euro_class_split,
            euro_class_emission=euro_class_emission,
            pt_zone_proportions=pt_zone_proportions,
            group_zone_proportions=_group_zone_proportions(pt_zone_proportions, config),
            pt_frequency=pt_frequency,
            pt_capillarity=pt_capillarity,
            pt_avg_cost=pt_avg_cost,
            pt_avg_time_diff=pt_avg_time_diff,
            group_weights=FragilityGroupIndex("fragility group weights", config.group_weights),
            **ethical_params,
            ethical_indicators={
                name: yearly_indicators_index(case, config.ethical_data[name], str(ETHICAL_YEAR))
                for name, case in CASES.items()
            } if config.enable_ethics else {},
        )

    def compute(
        self,
        inputs: Inputs,
        config: Config,
    ) -> tuple[Outputs, Expose]:

        # ---------------------------------------------------------------
        # Validate selectors
        # ---------------------------------------------------------------
        if config.policy not in ("cordon-based", "area-based"):
            raise ValueError(f"policy must be 'cordon-based' or 'area-based', got {config.policy!r}")
        if config.decision_strategy not in ("parallel", "sequential"):
            raise ValueError(f"decision_strategy must be 'parallel' or 'sequential', got {config.decision_strategy!r}")
        if config.time_shift_strategy not in ("flexible", "fixed"):
            raise ValueError(f"time_shift_strategy must be 'flexible' or 'fixed', got {config.time_shift_strategy!r}")
        if config.modal_shift_option not in ("no", "lpt", "active", "lpt+active"):
            raise ValueError(
                f"modal_shift_option must be 'no', 'lpt', 'active', or 'lpt+active', got {config.modal_shift_option!r}"
            )

        # ---------------------------------------------------------------
        # Shared timeseries index
        # ---------------------------------------------------------------
        ts = ConstTimeseriesIndex(
            "time range",
            np.array([
                (t - pd.Timestamp("00:00:00")).total_seconds()
                for t in pd.date_range(start="00:00:00", periods=12 * 24, freq="5min")
            ]),
        )

        # ---------------------------------------------------------------
        # [A] BaseFlowsModel
        # ---------------------------------------------------------------
        base_flows = BaseFlowsModel(
            inputs=BaseFlowsModel.Inputs(
                ts=ts,
                ts_inflow=inputs.ts_inflow,
            )
        )

        # ---------------------------------------------------------------
        # [B] BaseZonalFlowsModel
        # ---------------------------------------------------------------
        base_zonal_flows = BaseZonalFlowsModel(
            inputs=BaseZonalFlowsModel.Inputs(ts=ts),
            config=BaseZonalFlowsModel.Config(
                zones_ifi_mat=config.zone_ifi,
                zones_ifo_mat=config.zone_ifo,
                zones_t_mat=config.zone_t,
            )
        )

        # ---------------------------------------------------------------
        # [C] PolicyWindowModel
        # ---------------------------------------------------------------
        policy_window = PolicyWindowModel(
            PolicyWindowModel.Inputs(
                ts=ts,
                i_p_start_time=inputs.i_p_start_time,
                i_p_end_time=inputs.i_p_end_time,
            )
        )

        # ---------------------------------------------------------------
        # Exemption: per group with fragility groups (low-income exemption), else the policy scalar
        # ---------------------------------------------------------------
        group_income = ConstIndex(
            "income-fragile groups", group_flag("income"), axes=(FRAGILITY_GROUP_AXIS,)
        )
        if config.fragility_groups:
            exempted_group = FragilityGroupIndex(
                "exempted vehicles per group",
                inputs.i_p_fraction_exempted
                + (1 - inputs.i_p_fraction_exempted)
                * inputs.i_p_low_income_exempted
                * group_income,
            )
            exempted = Index(
                "exempted vehicles",
                (exempted_group * inputs.group_weights).sum(axis=FRAGILITY_GROUP_AXIS),
            )
        else:
            exempted_group = exempted = inputs.i_p_fraction_exempted

        # ---------------------------------------------------------------
        # [V,2] BehaviorModel — ModelVariant on decision_strategy
        # ---------------------------------------------------------------
        _behavior_common = dict(
            ts=ts,
            delta_from_start=policy_window.outputs.delta_from_start,
            delta_to_end=policy_window.outputs.delta_to_end,
            i_p_start_time=inputs.i_p_start_time,
            i_p_end_time=inputs.i_p_end_time,
            i_p_fraction_exempted=exempted_group,
            i_p_cost=inputs.i_p_cost,
            i_b_p50_cost=inputs.i_b_p50_cost,
            i_b_p50_anticipating=inputs.i_b_p50_anticipating,
            i_b_p50_postponing=inputs.i_b_p50_postponing,
            i_b_pt_capillarity=inputs.i_b_pt_capillarity,
            i_b_pt_frequency=inputs.i_b_pt_frequency,
            i_b_pt_cost=inputs.i_b_pt_cost,
            i_b_pt_time=inputs.i_b_pt_time,
            i_p_pt_capillarity_modification=inputs.i_p_pt_capillarity_modification,
            i_p_pt_frequency_modification=inputs.i_p_pt_frequency_modification,
            i_p_pt_cost_modification=inputs.i_p_pt_cost_modification,
            i_p_pt_time_modification=inputs.i_p_pt_time_modification,
            euro_class_split=inputs.euro_class_split,
            pt_capillarity=inputs.pt_capillarity,
            pt_frequency=inputs.pt_frequency,
            pt_avg_cost=inputs.pt_avg_cost,
            pt_avg_time_diff=inputs.pt_avg_time_diff,
            group_zone_proportions=inputs.group_zone_proportions,
            group_weights=inputs.group_weights,
            group_income=group_income,
            group_minors=ConstIndex("groups with minors", group_flag("minors"), axes=(FRAGILITY_GROUP_AXIS,)),
            group_elderly=ConstIndex("groups with elderly care", group_flag("elderly"), axes=(FRAGILITY_GROUP_AXIS,)),
            i_b_income_ratio=inputs.i_b_income_ratio,
            i_b_income_elasticity=inputs.i_b_income_elasticity,
            i_b_cost_multiplier_minors=inputs.i_b_cost_multiplier_minors,
            i_b_cost_multiplier_elderly=inputs.i_b_cost_multiplier_elderly,
            i_b_unskippable_income=inputs.i_b_unskippable_income,
            i_b_unskippable_minors=inputs.i_b_unskippable_minors,
            i_b_unskippable_elderly=inputs.i_b_unskippable_elderly,
            i_b_unmovable_income=inputs.i_b_unmovable_income,
            i_b_unmovable_minors=inputs.i_b_unmovable_minors,
            i_b_unmovable_elderly=inputs.i_b_unmovable_elderly,
            i_e_care_start=inputs.i_e_care_start,
            i_e_care_end=inputs.i_e_care_end,
        )
        _behavior_config_common = dict(
            policy=config.policy,
            modal_shift_option=config.modal_shift_option,
        )
        behavior: ModelVariant = ModelVariant(
            "BehaviorModel",
            variants={
                "parallel": ParallelBehaviorModel(
                    inputs=ParallelBehaviorModel.Inputs(**_behavior_common),
                    config=ParallelBehaviorModel.Config(**_behavior_config_common)
                ),
                "sequential": SequentialBehaviorModel(
                    inputs=SequentialBehaviorModel.Inputs(**_behavior_common),
                    config=SequentialBehaviorModel.Config(**_behavior_config_common)
                ),
            },
            selector=config.decision_strategy,
        )

        # ---------------------------------------------------------------
        # [D] TimeShiftModel
        # ---------------------------------------------------------------
        time_shift = TimeShiftModel(
            inputs=TimeShiftModel.Inputs(
                ts_inflow=inputs.ts_inflow,
                fraction_anticipating=behavior.outputs.fraction_anticipating,
                fraction_postponing=behavior.outputs.fraction_postponing,
                fraction_mode_shifted=behavior.outputs.fraction_mode_shifted,
                fraction_lost=behavior.outputs.fraction_lost,
                delta_from_start=policy_window.outputs.delta_from_start,
                delta_to_end=policy_window.outputs.delta_to_end,
                delta_before_start=policy_window.outputs.delta_before_start,
                delta_after_end=policy_window.outputs.delta_after_end,
                i_b_p50_anticipating=inputs.i_b_p50_anticipating,
                i_b_p50_postponing=inputs.i_b_p50_postponing,
                i_b_p50_anticipation=inputs.i_b_p50_anticipation,
                i_b_p50_postponement=inputs.i_b_p50_postponement,
            ),
            config=TimeShiftModel.Config(
                time_shift_strategy=config.time_shift_strategy
            )
        )

        # ---------------------------------------------------------------
        # [V.4] ModifiedInflowModel — ModelVariant on policy
        # ---------------------------------------------------------------
        _inflow_common = dict(
            ts=ts,
            ts_inflow=inputs.ts_inflow,
            ts_starting=inputs.ts_starting,
            total_base_inflow=base_flows.outputs.total_base_inflow,
            fraction_rigid=behavior.outputs.fraction_rigid,
            fraction_rigid_euro_class=behavior.outputs.fraction_rigid_euro_class,
            fraction_anticipating=behavior.outputs.fraction_anticipating,
            fraction_postponing=behavior.outputs.fraction_postponing,
            fraction_mode_shifted=behavior.outputs.fraction_mode_shifted,
            fraction_lost=behavior.outputs.fraction_lost,
            number_time_shifted=time_shift.outputs.number_time_shifted,
            number_mode_shifted=time_shift.outputs.number_mode_shifted,
            number_lost=time_shift.outputs.number_lost,
            delta_before_start=policy_window.outputs.delta_before_start,
            delta_after_end=policy_window.outputs.delta_after_end,
            delta_from_start=policy_window.outputs.delta_from_start,
            delta_to_end=policy_window.outputs.delta_to_end,
            i_p_start_time=inputs.i_p_start_time,
            i_p_end_time=inputs.i_p_end_time,
            i_p_fraction_exempted=exempted,
            i_p_cost=inputs.i_p_cost,
            i_b_p50_anticipation=inputs.i_b_p50_anticipation,
            i_b_p50_postponement=inputs.i_b_p50_postponement,
            i_b_p50_anticipating=inputs.i_b_p50_anticipating,
            i_b_p50_postponing=inputs.i_b_p50_postponing,
            euro_class_split=inputs.euro_class_split,
        )
        modified_flows: ModelVariant = ModelVariant(
            "ModifiedFlows",
            variants={
                "cordon-based": CordonModifiedFlowsModel(
                    inputs=CordonModifiedFlowsModel.Inputs(**_inflow_common)
                ),
                "area-based": AreaModifiedFlowsModel(
                    inputs=AreaModifiedFlowsModel.Inputs(**_inflow_common),
                    config=AreaModifiedFlowsModel.Config(time_shift_strategy=config.time_shift_strategy)
                ),
            },
            selector=config.policy,
        )

        # ---------------------------------------------------------------
        # [V.5] RevenueVariant — ModelVariant on policy
        # ---------------------------------------------------------------
        _revenue_common = dict(
            ts=ts,
            ts_inflow=inputs.ts_inflow,
            ts_starting=inputs.ts_starting,
            fraction_rigid=behavior.outputs.fraction_rigid,
            fraction_rigid_euro_class=behavior.outputs.fraction_rigid_euro_class,
            i_p_start_time=inputs.i_p_start_time,
            i_p_end_time=inputs.i_p_end_time,
            i_p_cost=inputs.i_p_cost,
        )
        revenue: ModelVariant = ModelVariant(
            "Revenue",
            variants={
                "cordon-based": CordonRevenueModel(
                    inputs=CordonRevenueModel.Inputs(**_revenue_common)
                ),
                "area-based": AreaRevenueModel(
                    inputs=AreaRevenueModel.Inputs(**_revenue_common)
                ),
            },
            selector=config.policy,
        )

        # ---------------------------------------------------------------
        # [E] TrafficModel
        # ---------------------------------------------------------------
        traffic = TrafficModel(
            inputs=TrafficModel.Inputs(
                ts_inflow=inputs.ts_inflow,
                ts_starting=inputs.ts_starting,
                modified_inflow=modified_flows.outputs.modified_inflow,
                modified_starting=modified_flows.outputs.modified_starting,
            )
        )

        # ---------------------------------------------------------------
        # [F] ModifiedZonalFlowsModel
        # ---------------------------------------------------------------
        modified_zonal_flows = ModifiedZonalFlowsModel(
            inputs=ModifiedZonalFlowsModel.Inputs(
                ts_inflow=inputs.ts_inflow,
                ts_starting=inputs.ts_starting,
                ts_traffic=traffic.outputs.ts_traffic,
                ts_inflow_zone_from_outside=base_zonal_flows.outputs.ts_inflow_zone_from_outside,
                ts_inflow_zone_from_inside=base_zonal_flows.outputs.ts_inflow_zone_from_inside,
                ts_inflow_zone=base_zonal_flows.outputs.ts_inflow_zone,
                ts_traffic_zone=base_zonal_flows.outputs.ts_traffic_zone,
                modified_inflow=modified_flows.outputs.modified_inflow,
                modified_starting=modified_flows.outputs.modified_starting,
                modified_traffic=traffic.outputs.modified_traffic,
            )
        )

        # ---------------------------------------------------------------
        # [G] EmissionsModel
        # ---------------------------------------------------------------
        emissions_model = EmissionsModel(
            inputs=EmissionsModel.Inputs(
                ts_traffic=traffic.outputs.ts_traffic,
                modified_traffic=traffic.outputs.modified_traffic,
                ts_traffic_zone=base_zonal_flows.outputs.ts_traffic_zone,
                modified_euro_class_split=modified_flows.outputs.modified_euro_class_split,
                modified_traffic_zone=modified_zonal_flows.outputs.modified_traffic_zone,
                euro_class_emission=inputs.euro_class_emission,
                euro_class_split=inputs.euro_class_split,
            )
        )

        # ---------------------------------------------------------------
        # [H] EthicalModel — CareEthicalModel (elderly, minors), TicketBurdenEthicalModel (income)
        # ---------------------------------------------------------------
        group_totals = _group_totals(
            inputs, ts, config.policy, behavior, time_shift, exempted_group
        )
        area_outcomes = (
            _area_outcomes(inputs, ts, behavior, group_totals, config.area_origins, config.areas)
            if config.area_origins is not None else {}
        )
        ethics_behavior = {}
        if config.enable_ethics and area_outcomes:
            ethics_behavior = _ethics_behavior_by_area(
                _ethics_behavior(inputs, ts, behavior, group_totals), area_outcomes, config.areas
            )
        # Built only when `enable_ethics` is set; ethics extraction always runs.
        ethical = None
        if config.enable_ethics:
            ethical = EthicalModel(
                inputs=EthicalModel.Inputs(
                    i_p_start_time=inputs.i_p_start_time,
                    i_p_end_time=inputs.i_p_end_time,
                    i_p_cost=inputs.i_p_cost,
                    euro_class_split=inputs.euro_class_split,
                    i_b_p50_postponing=inputs.i_b_p50_postponing,
                    i_b_p50_anticipating=inputs.i_b_p50_anticipating,
                    i_b_p50_postponement=inputs.i_b_p50_postponement,
                    i_b_p50_anticipation=inputs.i_b_p50_anticipation,
                    i_e_care_start=inputs.i_e_care_start,
                    i_e_care_end=inputs.i_e_care_end,
                    i_e_k_scale=inputs.i_e_k_scale,
                    i_e_mpi_weights_elderly=inputs.i_e_mpi_weights_elderly,
                    i_e_vulnerability_weights_elderly=inputs.i_e_vulnerability_weights_elderly,
                    i_e_sensibility_weights_elderly=inputs.i_e_sensibility_weights_elderly,
                    i_e_mpi_weights_minors=inputs.i_e_mpi_weights_minors,
                    i_e_vulnerability_weights_minors=inputs.i_e_vulnerability_weights_minors,
                    i_e_sensibility_weights_minors=inputs.i_e_sensibility_weights_minors,
                    i_e_mpi_weights_income=inputs.i_e_mpi_weights_income,
                    i_e_sensibility_weights_income=inputs.i_e_sensibility_weights_income,
                    indicators=inputs.ethical_indicators,
                    i_e_lost_harm=inputs.i_e_lost_harm,
                    i_e_max_extra_pt_time=inputs.i_e_max_extra_pt_time,
                    behavior=ethics_behavior,
                ),
                config=EthicalModel.Config(
                    data=config.ethical_data,
                    year=str(ETHICAL_YEAR),
                    crosswalk=config.ethical_crosswalk,
                    zones=np.asarray(config.in_zones),
                ),
            )

        # ---------------------------------------------------------------
        # Class attributes
        # ---------------------------------------------------------------
        # Named sub-model attributes for structured access
        self.base_flows = base_flows
        self.policy_window = policy_window
        self.behavior = behavior
        self.time_shift = time_shift
        self.modified_flows = modified_flows
        self.revenue = revenue
        self.traffic = traffic
        self.modified_zonal_flows = modified_zonal_flows
        self.emissions = emissions_model
        self.ethical = ethical
        self.in_zones = config.in_zones
        self.out_zones = config.out_zones
        self.all_zones = config.all_zones
        self.pt_zones = config.pt_zones
        # Statistical areas of the ethics side (area axis order) and their residents; None without
        # `enable_ethics`
        ethical_rows = (
            config.ethical_data[INCOME.name].query(f"anno == '{ETHICAL_YEAR}'")
            if config.ethical_data is not None else None
        )
        self.ethical_areas = ethical_rows["codice_area_statistica"].to_numpy() if ethical_rows is not None else None
        self.ethical_residents = ethical_rows["residenti"].to_numpy(dtype=float) if ethical_rows is not None else None
        # Share of the ZOI inflow sent by statistical areas with data (the rest has no MPI); None
        # without `fragility_groups`
        self.attributed_share = (
            float(config.area_origins.to_numpy().sum()) if config.area_origins is not None else None
        )

        # View/dashboard aliases — backward-compatible flat attribute access
        # used by view.py (plot_flow, plot_traffic, plot_emissions) and the
        # download callbacks in dashboard.py.
        self.TS_inflow = inputs.ts_inflow
        self.TS_starting = inputs.ts_starting
        self.TS_inflow_zone = base_zonal_flows.outputs.ts_inflow_zone
        self.TS_inflow_zone_from_inside = base_zonal_flows.outputs.ts_inflow_zone_from_inside
        self.TS_inflow_zone_from_outside = base_zonal_flows.outputs.ts_inflow_zone_from_outside
        self.TS_traffic_zone = base_zonal_flows.outputs.ts_traffic_zone
        self.I_modified_inflow = modified_flows.outputs.modified_inflow
        self.I_modified_inflow_zone = modified_zonal_flows.outputs.modified_inflow_zone
        self.I_traffic = traffic.outputs.ts_traffic
        self.I_modified_traffic = traffic.outputs.modified_traffic
        self.I_modified_traffic_zone = modified_zonal_flows.outputs.modified_traffic_zone
        self.I_emissions = emissions_model.outputs.emissions
        self.I_emissions_zone = emissions_model.outputs.emissions_zone
        self.I_modified_emissions = emissions_model.outputs.modified_emissions
        self.I_modified_emissions_zone = emissions_model.outputs.modified_emissions_zone

        # Policy parameters — aliased for direct external access
        self.I_P_start_time = inputs.i_p_start_time
        self.I_P_end_time = inputs.i_p_end_time
        self._I_P_cost_vector = inputs.i_p_cost
        self.I_P_cost = [
            Index(
                f"{inputs.i_p_cost.name}[{euro_class}]",
                inputs.i_p_cost.concrete_default[euro_class],
            )
            for euro_class in range(len(inputs.i_p_cost.concrete_default))
        ]
        self.I_P_fraction_exempted = inputs.i_p_fraction_exempted
        self.I_P_pt_frequency_modification = inputs.i_p_pt_frequency_modification
        self.I_P_pt_capillarity_modification = inputs.i_p_pt_capillarity_modification
        self.I_P_pt_cost_modification = inputs.i_p_pt_cost_modification
        self.I_P_pt_time_modification = inputs.i_p_pt_time_modification

        # Behavioural parameters — aliased for direct external access
        self.I_B_p50_cost = inputs.i_b_p50_cost
        self.I_B_p50_anticipating = inputs.i_b_p50_anticipating
        self.I_B_p50_postponing = inputs.i_b_p50_postponing
        self.I_B_p50_anticipation = inputs.i_b_p50_anticipation
        self.I_B_p50_postponement = inputs.i_b_p50_postponement
        self.I_B_pt_capillarity = inputs.i_b_pt_capillarity
        self.I_B_pt_frequency = inputs.i_b_pt_frequency
        self.I_B_pt_cost = inputs.i_b_pt_cost
        self.I_B_pt_time = inputs.i_b_pt_time

        # Geo/zone data — needed by dashboard and tests
        # self.in_zones = in_zones
        # self.out_zones = out_zones
        # self.all_zones = all_zones
        # self.aree_gdf_inside = aree_gdf_inside
        # self.zones_in_to_names = zones_in_to_names
        # self.names_in_to_zones = names_in_to_zones
        # self.pt_zones = pt_zones
        self.pt_zone_proportions = inputs.pt_zone_proportions

                # ---------------------------------------------------------------
        # Root super().__init__
        # ---------------------------------------------------------------
        return (
            MobilityModel.Outputs(
                total_base_inflow=base_flows.outputs.total_base_inflow,
                total_modified_inflow=modified_flows.outputs.total_modified_inflow,
                total_traffic=traffic.outputs.total_traffic,
                total_modified_traffic=traffic.outputs.total_modified_traffic,
                total_mode_shifted=time_shift.outputs.total_mode_shifted,
                total_time_shifted=time_shift.outputs.total_time_shifted,
                total_lost=time_shift.outputs.total_lost,
                total_paying=revenue.outputs.total_paying,
                modified_avg_cost=revenue.outputs.modified_avg_cost,
                total_paid=revenue.outputs.total_paid,
                total_emissions=emissions_model.outputs.total_emissions,
                total_modified_emissions=emissions_model.outputs.total_modified_emissions,
                **group_totals,
            ),
            MobilityModel.Expose(
                modified_inflow=modified_flows.outputs.modified_inflow,
                modified_inflow_zone=modified_zonal_flows.outputs.modified_inflow_zone,
                traffic=traffic.outputs.ts_traffic,
                traffic_zone=base_zonal_flows.outputs.ts_traffic_zone,
                modified_traffic=traffic.outputs.modified_traffic,
                modified_traffic_zone=modified_zonal_flows.outputs.modified_traffic_zone,
                emissions=emissions_model.outputs.emissions,
                emissions_zone=emissions_model.outputs.emissions_zone,
                modified_emissions=emissions_model.outputs.modified_emissions,
                modified_emissions_zone=emissions_model.outputs.modified_emissions_zone,
                ts_inflow=inputs.ts_inflow,
                ts_starting=inputs.ts_starting,
                ts_inflow_zone_from_inside=base_zonal_flows.outputs.ts_inflow_zone_from_inside,
                ts_inflow_zone_from_outside=base_zonal_flows.outputs.ts_inflow_zone_from_outside,
                ts_inflow_zone=base_zonal_flows.outputs.ts_inflow_zone,
                ts_traffic_zone=base_zonal_flows.outputs.ts_traffic_zone,
                ethical_delta_mpi=ethical.outputs.delta_mpi if ethical else {},
                area_outcomes=area_outcomes,
            ),
        )


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------


#: Engine functions of the model (``functions=`` of ``Evaluation.evaluate``).
MOBILITY_FUNCTIONS = {
    "ts_solve": NumpyBackend.adapt(ts_solve),
    "ts_b_choose": NumpyBackend.adapt(ts_b_choose),
    "ts_anticipate": NumpyBackend.adapt(ts_anticipate),
    "ts_postpone": NumpyBackend.adapt(ts_postpone),
}


def fold_cost_overrides(model: MobilityModel, overrides: dict | None) -> dict:
    """Fold per-euro-class ticket-cost overrides into the cost vector.

    The ticket cost is one vector input (``model._I_P_cost_vector``), exposed
    as one scalar ``Index`` per euro class (``model.I_P_cost``) so that it can
    be tuned class by class. Returns a copy of *overrides* where the per-class
    entries are replaced by one override of the vector.
    """
    overrides = dict(overrides or {})
    cost_values = None
    for euro_class, cost_index in enumerate(model.I_P_cost):
        if cost_index in overrides:
            if cost_values is None:
                cost_values = np.array(model._I_P_cost_vector.concrete_default, copy=True)
            cost_values[euro_class] = overrides.pop(cost_index)
    if cost_values is not None:
        overrides[model._I_P_cost_vector] = cost_values
    return overrides


def evaluate_model(
    model: MobilityModel,
    overrides: dict | None,
    size: int = 1,
    rng: int | None = None,
    extra_indexes: list | None = None,
) -> EvaluationResult:
    """Evaluate *model* under optional per-index value *overrides*.

    Builds a fresh :class:`Scenario` per call instead of mutating the
    model's own ``Index`` nodes in place, so the same model instance can be
    re-evaluated under different UI-selected parameter values concurrently.

    *rng* is a seed: it is turned into a :class:`numpy.random.Generator`, so
    that distribution-backed parameters get independent draws (an integer passed
    straight to the ensemble would restart the same stream for each of them).

    *extra_indexes* are sub-model indexes to read from the result besides the
    model's own, e.g. ``m.ethical.expose.elderly.vulnerability``.

    Same evaluation as ``MobilityEvaluator.evaluate`` (in
    ``bdt_mobility.simulation.backend``), without the post-processing.

    Returns
    -------
    EvaluationResult
        Use :meth:`EvaluationResult.expected_value` to extract scalars/series.
    """
    overrides = fold_cost_overrides(model, overrides)

    scenario = Scenario(model, overrides=overrides)
    return Evaluation(scenario).evaluate(
        [*model.indexes, *extra_indexes] if extra_indexes else None,
        ensemble=DistributionEnsemble(
            scenario, size=size, rng=None if rng is None else np.random.default_rng(rng)
        ),
        functions=MOBILITY_FUNCTIONS,
        backend=NumpyBackend,
    )


def compute_kpis(m: MobilityModel, evals: EvaluationResult) -> dict:
    """Compute scalar KPIs from an :class:`EvaluationResult`.

    Parameters
    ----------
    m :
        The evaluated :class:`MobilityModel`.
    evals :
        Output of :func:`evaluate_model`.

    Returns
    -------
    dict
        Human-readable KPI name → scalar value.
    """
    def _round_eval(v, r: int = 0):
        if r == 0:
            return int(v.item())
        else:
            return round(v.item(), r)

    return {
        "Base inflow [veh/day]": _round_eval(evals.expected_value(m.outputs.total_base_inflow), 0),
        "Mode-shifted inflow [veh/day]": _round_eval(evals.expected_value(m.outputs.total_mode_shifted), 0),
        "Time-shifted inflow [veh/day]": _round_eval(evals.expected_value(m.outputs.total_time_shifted), 0),
        "Lost inflow [veh/day]": _round_eval(evals.expected_value(m.outputs.total_lost), 0),
        "Modified inflow [veh/day]": _round_eval(evals.expected_value(m.outputs.total_modified_inflow), 0),
        "Inflow difference [veh/day]": (
            _round_eval(evals.expected_value(m.outputs.total_modified_inflow), 0)
            - _round_eval(evals.expected_value(m.outputs.total_base_inflow), 0)
        ),
        "Base traffic [max veh]": _round_eval(evals.expected_value(m.outputs.total_traffic), 0),
        "Modified traffic [max veh]": _round_eval(evals.expected_value(m.outputs.total_modified_traffic), 0),
        "Traffic difference [max veh]": (
            _round_eval(evals.expected_value(m.outputs.total_modified_traffic), 0)
            - _round_eval(evals.expected_value(m.outputs.total_traffic), 0)
        ),
        "Paying inflow [veh/day]": _round_eval(evals.expected_value(m.outputs.total_paying), 0),
        "Average cost [€/day]": _round_eval(evals.expected_value(m.outputs.modified_avg_cost), 2),
        "Collected fees [€/day]": _round_eval(evals.expected_value(m.outputs.total_paid), 2),
        "Base emissions [NOx gr/day]": _round_eval(evals.expected_value(m.outputs.total_emissions), 0),
        "Emissions [NOx gr/day]": _round_eval(evals.expected_value(m.outputs.total_modified_emissions), 0),
        "Emissions difference [NOx gr/day]": (
            _round_eval(evals.expected_value(m.outputs.total_modified_emissions), 0)
            - _round_eval(evals.expected_value(m.outputs.total_emissions), 0)
        ),
    }


# KPIs of compute_kpis that split by fragility group (traffic and emissions don't)
_GROUP_KPI_OUTPUTS = {
    "Base inflow [veh/day]": "total_base_inflow_group",
    "Mode-shifted inflow [veh/day]": "total_mode_shifted_group",
    "Time-shifted inflow [veh/day]": "total_time_shifted_group",
    "Lost inflow [veh/day]": "total_lost_group",
    "Modified inflow [veh/day]": "total_modified_inflow_group",
    "Paying inflow [veh/day]": "total_paying_group",
    "Paying base inflow [veh/day]": "total_paying_inflow_group",
    "Collected fees [€/day]": "total_paid_group",
}


def compute_group_kpis(m: MobilityModel, evals: EvaluationResult, by: str = "group") -> dict[str, dict]:
    """Compute the KPIs of :func:`compute_kpis` per fragility group.

    Parameters
    ----------
    m :
        The evaluated :class:`MobilityModel`.
    evals :
        Output of :func:`evaluate_model`.
    by :
        ``"group"``: the 8 disjoint groups, summing to :func:`compute_kpis`; ``"case"``:
        non-fragile plus one row per case (rows overlap, never sum them).

    Returns
    -------
    dict
        Group (or case) label → KPI name → value; "Paying base inflow" counts only the inflow.
    """
    groups = np.eye(len(GROUP_LABELS))
    if by == "group":
        rows = dict(zip(GROUP_LABELS, groups))
    elif by == "case":
        rows = {GROUP_LABELS[0]: groups[0], **{case: group_flag(case) for case in GROUP_CASES}}
    else:
        raise ValueError(f"by must be 'group' or 'case', got {by!r}")

    values = {
        name: np.asarray(evals.expected_value(getattr(m.outputs, field))).reshape(-1)
        for name, field in _GROUP_KPI_OUTPUTS.items()
    }
    kpis = {}
    for label, members in rows.items():
        v = {name: float(members @ x) for name, x in values.items()}
        base, modified = int(v["Base inflow [veh/day]"]), int(v["Modified inflow [veh/day]"])
        paying, paid = v["Paying inflow [veh/day]"], v["Collected fees [€/day]"]
        kpis[label] = {
            "Base inflow [veh/day]": base,
            "Mode-shifted inflow [veh/day]": int(v["Mode-shifted inflow [veh/day]"]),
            "Time-shifted inflow [veh/day]": int(v["Time-shifted inflow [veh/day]"]),
            "Lost inflow [veh/day]": int(v["Lost inflow [veh/day]"]),
            "Modified inflow [veh/day]": modified,
            "Inflow difference [veh/day]": modified - base,
            "Paying inflow [veh/day]": int(paying),
            "Paying base inflow [veh/day]": int(v["Paying base inflow [veh/day]"]),
            "Average cost [€/day]": round(paid / paying, 2) if paying > 0 else 0.0,
            "Collected fees [€/day]": round(paid, 2),
        }
    return kpis


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging_level)
    logging.info(
        f"Building MobilityModel (policy={config_params['policy']!r}, decision={config_params['decision_strategy']!r}, "
        f"shift={config_params['time_shift_strategy']!r}, modal={config_params['modal_shift_option']!r}) …"
    )
    with timed():
        logging.debug("Default config construction")
        default_config = MobilityModel.default_config(
            config_params=config_params
        )
        logging.debug("Default inputs construction")
        default_inputs = MobilityModel.default_inputs(
            config=default_config, 
            policy_params=policy_params, 
            behavioral_params=behavioral_params
        )
        logging.debug("Model construction")
        mod = MobilityModel(
            config=default_config,
            inputs=default_inputs,
        )
        logging.debug(f"Model constructed: {mod.name}  indexes: {len(mod.indexes)}")

        logging.debug("Evaluating...")
        result = evaluate_model(mod, overrides=None, size=10, rng=17 * 11)

        logging.debug("KPIs...")
        kpis = compute_kpis(m=mod, evals=result)

        logging.info("Printing all the KPIs")
        for name, value in kpis.items():
            print(f"  {name}: {value}")
