"""Fragility groups: per-group transport outcomes and the ethics inputs built from them."""

from __future__ import annotations

from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from civic_digital_twins.dt_model import ConstIndex, Index
from civic_digital_twins.dt_model.engine.frontend import graph

from bdt_mobility.model.axis import (
    AREA_AXIS,
    ECL_AXIS,
    FRAGILITY_GROUP_AXIS,
    TIME_AXIS,
    ZONE_PT_AXIS,
    FragilityGroupIndex,
    ZonePtIndex,
)
from bdt_mobility.model.config_vars import ETHICAL_YEAR
from bdt_mobility.modules.ethics.model import (
    GROUP_LABELS,
    area_origin_shares,
    cell_probabilities,
    driver_group_weights,
    group_shares,
    zone_group_weights,
)
from bdt_mobility.utils import constants
from bdt_mobility.utils.config import logging
from bdt_mobility.utils.paths import PathRegistry


def group_totals(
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


def ethics_behavior(
    inputs: Any, ts: Any, behavior: Any, totals: dict[str, FragilityGroupIndex]
) -> dict[str, Index]:
    """City-wide share of each group's daily inflow per outcome; base of the per-area inputs."""
    fractions = behavior.outputs
    in_window = (ts >= inputs.i_p_start_time) & (ts <= inputs.i_p_end_time)
    inflow = inputs.group_weights * inputs.ts_inflow
    base = totals["total_base_inflow_group"]
    divisor = graph.where(base > 0.0, base, 1.0)
    forced = behavior.expose.forced_share_euro_class
    return dict(
        group_drivers=base,
        paid_share_euro_class=Index(
            "paid share per group and euro level",
            graph.piecewise(
                (fractions.fraction_rigid_euro_class_group * inflow, in_window), (0.0, True)
            ).sum(axis=TIME_AXIS) / divisor,
            axes=(FRAGILITY_GROUP_AXIS, ECL_AXIS),
        ),
        forced_share_euro_class=Index(
            "forced share per group and euro level",
            graph.piecewise(
                (fractions.fraction_rigid_group * forced * inflow, in_window),
                (0.0, True),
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
        pt_extra_minutes=pt_extra_minutes(inputs),
    )


def ethics_behavior_by_area(
    city: dict[str, Index], outcomes: dict[str, Index], areas: pd.DataFrame
) -> dict[str, Index]:
    """Inputs of :class:`BehaviorEffectModel` per area of origin, scaled by its trips per resident;
    the payers' euro-class mix and forced part stay city-wide."""
    paid_ecl = city["paid_share_euro_class"]
    paid = paid_ecl.sum(axis=ECL_AXIS)
    mix = graph.where(paid > 0.0, paid_ecl / graph.where(paid > 0.0, paid, 1.0), 0.0)
    forced = graph.where(
        paid > 0.0, city["forced_share_euro_class"] / graph.where(paid > 0.0, paid, 1.0), 0.0
    )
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
        forced_share_euro_class=Index(
            "forced share per group, area and euro level",
            outcomes["paid_share"] * forced,
            axes=(FRAGILITY_GROUP_AXIS, AREA_AXIS, ECL_AXIS),
        ),
        time_shifted_share=outcomes["time_shifted_share"],
        mode_shifted_share_zone=outcomes["mode_shifted_share_zone"],
        lost_share=outcomes["lost_share"],
        exposure=ConstIndex("exposure scale per area", scale, axes=(AREA_AXIS,)),
    )


def pt_extra_minutes(inputs: Any) -> ZonePtIndex:
    # pt_avg_time_diff = car minus PT duration, negative where PT is slower
    return ZonePtIndex("extra minutes of pt over car", -inputs.pt_avg_time_diff)


def area_outcomes(
    inputs: Any, ts: Any, behavior: Any, totals: dict[str, FragilityGroupIndex],
    area_origins: pd.DataFrame, areas: pd.DataFrame,
) -> dict[str, Index]:
    """Outcome shares of the trips into the ZOI per group and area: the mean of the area's origin
    zones, weighted by the drivers it sends (0 if none)."""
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


def group_zone_proportions(pt_zone_proportions: ZonePtIndex, config: Any) -> Index:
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


def origin_group_weights(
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
