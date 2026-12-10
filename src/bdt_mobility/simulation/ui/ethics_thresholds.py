"""Ethics indicators of the dashboard, computed from the output data of a case.

The model computes the fragility levels and sends them with the MPI and the residents
(``MobilityOutput.ethics_data``, per group, by statistical area and by covered zone); which
numbers to show is the view's choice, made here: counts and means over the model's data, no
modelling rule. Plain numpy on the output, without the model: the dashboard driven by the API
imports it too.

``data`` is the :class:`~bdt_mobility.simulation.backend.output.EthicsData` of one case and
``group`` a key of :func:`~bdt_mobility.simulation.backend.output.ethics_group`.
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "TOTAL",
    "area_levels",
    "case_indicators",
    "group_delta",
    "group_deltas",
    "level_changes",
    "member_groups",
    "zone_levels",
]

#: Key of the whole population (both axes ``total``).
TOTAL = "total/total"


def _measures(maps, names, keys=None):
    """``(keys, *arrays)``: the measures ``names`` over the keys of the maps (only ``keys`` if
    given)."""
    keys = sorted(maps["baseline"].values) if keys is None else [
        k for k in keys if k in maps["baseline"].values]
    return (keys, *(np.array([maps[m].values[k] for k in keys], dtype=float) for m in names))


def _mean(delta, residents) -> float:
    """Mean weighted by the residents; NaN without residents."""
    return float(np.average(delta, weights=residents)) if residents.sum() else float("nan")


def area_levels(data, group: str = TOTAL) -> dict[str, np.ndarray]:
    """Per statistical area, by area key: ``area``, level ``before`` and ``after`` the policy,
    ``delta`` MPI and ``residents`` of the group."""
    areas, baseline, modified, before, after, residents = _measures(
        data.areas[group], ("baseline", "modified", "baseline_level", "modified_level",
                            "residents"))
    return dict(area=np.array(areas), before=before.astype(int), after=after.astype(int),
                delta=modified - baseline, residents=residents)


def zone_levels(data, group: str = TOTAL, zones=None) -> tuple[dict[int, int], dict[int, int]]:
    """``({zone: level before}, {zone: level after})`` on the covered zones (only ``zones`` if
    given)."""
    keys, before, after = _measures(data.zones[group], ("baseline_level", "modified_level"),
                                    zones)
    return (dict(zip(keys, before.astype(int).tolist())),
            dict(zip(keys, after.astype(int).tolist())))


def member_groups(data) -> list[str]:
    """The groups of the case without totals: every axis the case carries split (the axes it
    does not carry stay ``total``), e.g. ``female/total`` and ``male/total`` for a case by
    gender only."""
    def split(group):
        return sum(g != "total" for g in group.split("/"))

    most = max(split(g) for g in data.areas)
    return [g for g in data.areas if split(g) == most]


def group_delta(data, group: str = TOTAL, zones=None) -> float:
    """Delta MPI of the group, mean weighted by its residents: over the statistical areas, or
    over ``zones`` (covered ones) if given."""
    maps = data.areas[group] if zones is None else data.zones[group]
    _, baseline, modified, residents = _measures(maps, ("baseline", "modified", "residents"),
                                                 zones)
    return _mean(modified - baseline, residents)


def group_deltas(data, area=None) -> list[tuple[str, float, float]]:
    """``(group, delta MPI, residents)`` of every member group (:func:`member_groups`): the mean
    over the statistical areas weighted by the residents of the group and all its residents, or
    the values of the statistical ``area`` (its key) if given."""
    rows = []
    for group in member_groups(data):
        if area is None:
            residents = area_levels(data, group)["residents"].sum()
            rows.append((group, group_delta(data, group), float(residents)))
        else:
            levels = area_levels(data, group)
            at = int(np.flatnonzero(levels["area"] == area)[0])
            rows.append((group, float(levels["delta"][at]), float(levels["residents"][at])))
    return rows


def case_indicators(data) -> dict:
    """Over the statistical areas: ``mean`` delta MPI of the whole population weighted by the
    residents and its ``max``; areas ``raised`` a level and their ``raised_residents``; areas in
    the two highest levels without and with the policy (``high``, a pair); the member groups
    (:func:`member_groups`) with the highest and the lowest mean delta MPI, ``top`` and
    ``bottom`` as ``(group, value)``, the first on a tie."""
    areas = area_levels(data)
    raised = areas["after"] > areas["before"]
    high = len(data.thresholds) - 1
    groups = member_groups(data)
    means = [group_delta(data, g) for g in groups]
    top, bottom = int(np.nanargmax(means)), int(np.nanargmin(means))
    return dict(
        mean=_mean(areas["delta"], areas["residents"]),
        max=float(areas["delta"].max()),
        raised=int(raised.sum()),
        raised_residents=int(areas["residents"][raised].sum()),
        high=(int((areas["before"] >= high).sum()), int((areas["after"] >= high).sum())),
        top=(groups[top], means[top]),
        bottom=(groups[bottom], means[bottom]),
    )


def level_changes(reference, scenario, group: str = TOTAL) -> tuple[int, int]:
    """``(up, down)``: statistical areas at a higher and at a lower level with the policy of
    ``scenario`` than with that of ``reference`` (the data of one case in two scenarios)."""
    a, b = area_levels(reference, group), area_levels(scenario, group)
    _, ia, ib = np.intersect1d(a["area"], b["area"], return_indices=True)
    after_a, after_b = a["after"][ia], b["after"][ib]
    return int((after_b > after_a).sum()), int((after_b < after_a).sum())
