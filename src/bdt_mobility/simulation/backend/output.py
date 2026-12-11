"""Plain evaluation-result types shared by the backend, the REST API and the dashboard.

Deliberately dependency-free (numpy only): the HTTP-driven dashboard builds
these from JSON without importing the model or ``civic_digital_twins``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = ["METRICS", "EthicsMap", "MetricSeries", "MobilityOutput"]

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


@dataclass(eq=False)
class EthicsMap:
    """Per-zone values of one ethics output (zone index -> value; NaN = no value)."""

    column: str
    values: dict[int, float]


@dataclass(eq=False)
class MobilityOutput:
    """Result of one evaluation of the mobility model.

    ``ethics`` is ``{case: {gender: EthicsMap}}`` with the Δ-MPI maps, or
    ``None`` when the ethics module is disabled.
    """

    series: dict[str, MetricSeries]
    kpis: dict[str, float]
    ethics: dict[str, dict[str, EthicsMap]] | None = None
