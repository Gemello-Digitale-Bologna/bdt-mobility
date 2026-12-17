"""Normalization techniques.

A technique is a function ``technique(data, indicator, year)`` with ``data`` the case's
indicator columns of every year (one row per area and year, with the ``residenti`` column) and
``year`` the simulated year, returning a :class:`Scale`, one value or one per group. The
indicators stay in the graph, so a scenario can override them.

The case model's config picks the technique of the structural indicators; perceived ones are
used as is.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

import numpy as np
import pandas as pd

from .data_loader import group_array

if TYPE_CHECKING:
    from .indicators import Indicator, StructuralIndicator

# Scale fixed in time of :func:`ampi_range` (AMPI): the base year and the years pooled for min and
# max, the same for every year simulated.
AMPI_BASE_YEAR = "2023"
AMPI_YEARS = ("2022", "2023")


@dataclass(frozen=True)
class Scale:
    """``normalized = base ± 100 · (x − center) / span``, ``-`` for inverse indicators: ``base`` at
    ``center``, 100 points per ``span``; ``base`` everywhere when ``span`` is 0. ``center`` and
    ``span`` are one value or a ``POPULATION_SHAPE`` array, one per group. With ``reciprocal``,
    ``x`` is ``1 / x`` and the sign is not flipped."""

    base: float
    center: float | np.ndarray
    span: float | np.ndarray
    reciprocal: bool = False


Normalization = Callable[[pd.DataFrame, "Indicator", str], Scale]


def as_is(data: pd.DataFrame, indicator: Indicator, year: str) -> Scale:
    """Indicators used as they are."""
    return Scale(base=0.0, center=0.0, span=100.0)


def reference_range(data: pd.DataFrame, indicator: StructuralIndicator, year: str) -> Scale:
    """100 at ``ref``, the total column's population-weighted mean in ``year``; 100 points per
    ``max − min``, one range over every group in ``year``."""
    return _reference_range(data, indicator, year, (year, year))


def ampi_range(data: pd.DataFrame, indicator: StructuralIndicator, year: str) -> Scale:
    """:func:`reference_range` on ``AMPI_BASE_YEAR`` and ``AMPI_YEARS`` whatever ``year``: one
    scale for every year, so the MPI of different years compare. With
    ``history_years=AMPI_YEARS`` for the levels."""
    return _reference_range(data, indicator, AMPI_BASE_YEAR, AMPI_YEARS)


def _reference_range(
    data: pd.DataFrame, indicator: StructuralIndicator, ref_year: str, years: tuple[str, str]
) -> Scale:
    low, high = value_range(data, indicator, years)
    ref = reference_value(data, indicator.name, ref_year)
    return Scale(base=100.0, center=ref, span=high - low)


def column_min_max(data: pd.DataFrame, indicator: StructuralIndicator, year: str) -> Scale:
    """As :func:`reference_range`, per group column: 100 at the column's mean in ``year``,
    weighted by the area's residents; one range per column over every area in ``year``."""
    rows = data[data["anno"] == year]
    if rows.empty:
        raise ValueError(f"{indicator.name}: no data in {year}")
    values = group_array(rows, indicator)
    residents = rows["residenti"].to_numpy(dtype=float)
    ref = np.tensordot(residents, values, axes=1) / residents.sum()
    return Scale(base=100.0, center=ref, span=values.max(axis=0) - values.min(axis=0))


def ratio(data: pd.DataFrame, indicator: StructuralIndicator, year: str) -> Scale:
    """``100 · x / ref``, ``ref`` as in :func:`reference_range`; ``100 · ref / x`` for inverse
    indicators."""
    ref = reference_value(data, indicator.name, year)
    if indicator.inverse:
        return Scale(base=100.0, center=1 / ref, span=1 / ref, reciprocal=True)
    return Scale(base=100.0, center=ref, span=ref)


def value_range(
    data: pd.DataFrame, indicator: StructuralIndicator, years: tuple[str, str]
) -> tuple[float, float]:
    """Lowest and highest value of the indicator, over every area and group, in ``years``."""
    rows = data[data["anno"].between(*years)]
    if rows.empty:
        raise ValueError(f"{indicator.name}: no data in {'-'.join(years)}")
    values = rows[list(indicator.columns.values())].to_numpy(dtype=float)
    return float(values.min()), float(values.max())


def reference_value(data: pd.DataFrame, column: str, year: str) -> float:
    """Population-weighted mean of ``column`` across areas in ``year``."""
    rows = data[data["anno"] == year]
    if rows.empty:
        raise ValueError(f"{column}: no data in {year}")
    residents = rows["residenti"].sum()
    if residents <= 0:
        raise ValueError(f"{column}: no residents in {year}")
    return float((rows[column] * rows["residenti"]).sum() / residents)
