"""Plain evaluation-result types shared by the backend, the REST API and the dashboard.

Deliberately dependency-free (numpy only): the HTTP-driven dashboard builds
these from JSON without importing the model or ``civic_digital_twins``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = ["GROUP_VIEWS", "METRICS", "EthicsMap", "MetricSeries", "MobilityOutput", "ethics_group"]

#: Views of ``MobilityOutput.group_kpis``: disjoint fragility groups, or overlapping cases.
GROUP_VIEWS: tuple[str, ...] = ("group", "case")

#: Metrics with a time series, in display order.
METRICS: tuple[str, ...] = ("inflow", "traffic", "emissions")


@dataclass(eq=False)
class MetricSeries:
    """Expected-value time series of one metric (5-minute steps over one day).

    ``base``/``modified`` are the totals over the zone of interest, shape
    ``(T,)``; ``base_zone``/``modified_zone`` the per-zone series, shape
    ``(Z, T)``, rows in the order of the backend's zones.
    """

    base: np.ndarray
    modified: np.ndarray
    base_zone: np.ndarray
    modified_zone: np.ndarray


def ethics_group(*groups: str) -> str:
    """Key of a population group in ``MobilityOutput.ethics``: its group on each population
    axis, in the order of the schema's ``ethical_axes``, e.g. ``"female/total"``."""
    return "/".join(groups)


@dataclass(eq=False)
class EthicsMap:
    """Per-zone (or per-area) values of one ethics output (key -> value; NaN = no value)."""

    column: str
    values: dict[int, float]


@dataclass(eq=False)
class MobilityOutput:
    """Result of one evaluation of the mobility model.

    ``ethics`` is ``{case: {group: EthicsMap}}`` with the Δ-MPI maps (see
    :func:`ethics_group`), or ``None`` when the ethics module is disabled. A case has the
    groups of the axes it carries, ``total`` on the others; zones it does not cover have no
    value. The other fields need ``fragility_groups``; ``ethics_areas`` is keyed by
    statistical-area code (NaN = sends no drivers).
    """

    series: dict[str, MetricSeries]
    kpis: dict[str, float]
    ethics: dict[str, dict[str, EthicsMap]] | None = None
    group_kpis: dict[str, dict[str, dict[str, float]]] | None = None
    income_ratio: float | None = None
    ethics_areas: dict[str, dict[str, EthicsMap]] | None = None
    flagged_areas: list[int] | None = None
    attributed_share: float | None = None
