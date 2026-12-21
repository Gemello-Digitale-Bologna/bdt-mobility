"""Ethics indicators of the dashboard, computed from the output data of a case.

The model computes the fragility levels and sends them with the MPI and the residents
(``MobilityOutput.ethics_data``, per group, by statistical area and by covered zone); which
numbers to show is the view's choice, made here: counts and means over the model's data, no
modelling rule. Plain numpy on the output, without the model: the dashboard driven by the API
imports it too. Each indicator returns a small dataclass, which the charts and :mod:`.overview`
show.

``data`` is the :class:`~bdt_mobility.simulation.backend.output.EthicsData` of one case and
``group`` a key of :func:`~bdt_mobility.simulation.backend.output.ethics_group`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from bdt_mobility.simulation.ui.utils.before_after import BeforeAfter

__all__ = [
    "TOTAL",
    "AreaLevels",
    "CaseIndicators",
    "GroupDelta",
    "LevelChanges",
    "area_levels",
    "case_indicators",
    "group_delta",
    "group_deltas",
    "level_changes",
    "member_groups",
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


@dataclass(frozen=True)
class AreaLevels:
    """Per statistical area of a group (arrays in the order of ``area``, the area keys): its
    fragility ``level`` without and with the policy, the ``delta_mpi`` and the ``residents``."""

    area: np.ndarray
    level: BeforeAfter
    delta_mpi: np.ndarray
    residents: np.ndarray


@dataclass(frozen=True)
class GroupDelta:
    """The delta MPI of a population ``group`` and its ``residents``."""

    group: str
    delta: float
    residents: float


@dataclass(frozen=True)
class CaseIndicators:
    """A case over the statistical areas, for a population group (the whole population by
    default): the ``mean`` delta MPI weighted by the residents and its ``max``; the number of
    ``areas``, the areas ``raised`` a level and their ``raised_residents``; the areas in the two
    highest levels (``high``) without and with the policy; the member groups with the highest
    and the lowest mean delta MPI, ``top`` and ``bottom`` as ``(group, value)``."""

    mean: float
    max: float
    areas: int
    raised: int
    raised_residents: int
    high: BeforeAfter
    top: tuple[str, float]
    bottom: tuple[str, float]


@dataclass(frozen=True)
class LevelChanges:
    """The statistical areas at a higher (``up``) and at a lower (``down``) level in a scenario
    than in a reference."""

    up: int
    down: int


def area_levels(data, group: str = TOTAL) -> AreaLevels:
    areas, baseline, modified, before, after, residents = _measures(
        data.areas[group], ("baseline", "modified", "baseline_level", "modified_level",
                            "residents"))
    return AreaLevels(area=np.array(areas),
                      level=BeforeAfter(before.astype(int), after.astype(int)),
                      delta_mpi=modified - baseline, residents=residents)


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


def group_deltas(data, area=None) -> list[GroupDelta]:
    """Every member group (:func:`member_groups`): the mean over the statistical areas weighted
    by the residents of the group and all its residents, or the values of the statistical
    ``area`` (its key) if given."""
    rows = []
    for group in member_groups(data):
        levels = area_levels(data, group)
        if area is None:
            rows.append(GroupDelta(group, group_delta(data, group),
                                   float(levels.residents.sum())))
        else:
            at = int(np.flatnonzero(levels.area == area)[0])
            rows.append(GroupDelta(group, float(levels.delta_mpi[at]),
                                   float(levels.residents[at])))
    return rows


def case_indicators(data, group: str = TOTAL) -> CaseIndicators:
    """The indicators of a case, over the residents of ``group`` (the member groups of
    :func:`member_groups`, the first on a tie)."""
    areas = area_levels(data, group)
    raised = areas.level.delta > 0
    high = len(data.thresholds) - 1
    groups = member_groups(data)
    means = [group_delta(data, g) for g in groups]
    top, bottom = int(np.nanargmax(means)), int(np.nanargmin(means))
    return CaseIndicators(
        mean=_mean(areas.delta_mpi, areas.residents),
        max=float(areas.delta_mpi.max()),
        areas=len(areas.area),
        raised=int(raised.sum()),
        raised_residents=int(areas.residents[raised].sum()),
        high=BeforeAfter(int((areas.level.before >= high).sum()),
                         int((areas.level.after >= high).sum())),
        top=(groups[top], means[top]),
        bottom=(groups[bottom], means[bottom]),
    )


def level_changes(reference, scenario, group: str = TOTAL) -> LevelChanges:
    """The statistical areas at another level with the policy of ``scenario`` than with that of
    ``reference`` (the data of one case in two scenarios)."""
    a, b = area_levels(reference, group), area_levels(scenario, group)
    _, ia, ib = np.intersect1d(a.area, b.area, return_indices=True)
    after_a, after_b = a.level.after[ia], b.level.after[ib]
    return LevelChanges(up=int((after_b > after_a).sum()), down=int((after_b < after_a).sum()))
