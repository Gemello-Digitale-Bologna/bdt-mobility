"""Reading the ethical data: the indicator columns of a case, statistical areas → simulation
zones."""

from __future__ import annotations

import logging
from functools import reduce

import numpy as np
import pandas as pd

from bdt_mobility.model.axis import (
    CITIZENSHIP_AXIS,
    GENDER_AXIS,
    POPULATION,
    POPULATION_AXES,
    POPULATION_SHAPE,
    Citizenship,
    Gender,
)
from bdt_mobility.utils.paths import PathRegistry

from .indicators import Case, Indicator, PerceivedIndicator, StructuralIndicator

logger = logging.getLogger(__name__)

KEY_COLUMNS = ["codice_area_statistica", "anno"]
# Residents per group, columns named as an indicator's: ``residenti``, ``residenti_female``, ...
RESIDENTS = Indicator("residenti", mpi_weight=0.0, axes=POPULATION_AXES)
# Population partial column of each group axis and its label of each member.
POPULATION_LABELS = {
    GENDER_AXIS: ("sesso", {Gender.MALE: "Maschi", Gender.FEMALE: "Femmine"}),
    CITIZENSHIP_AXIS: (
        "cittadinanza", {Citizenship.ITALIANI: "Italiana", Citizenship.STRANIERI: "Straniera"}
    ),
}


def load_indicators(case: Case) -> pd.DataFrame:
    """Indicator columns of a case, one row per (area, year) over all years; fails if a column is
    missing. A missing structural value is the mean of its column in the year, weighted by the
    group's residents; fails if the column has no values in the year.

    Structural columns are read from their ``source``; perceived columns from the row of the
    case's survey category, the same for every area; the residents of every group
    (``RESIDENTS.columns``) from the population partial.
    """
    structural = [i for i in case.indicators if isinstance(i, StructuralIndicator)]
    frames = []
    for source in dict.fromkeys(i.source for i in structural):
        df = pd.read_parquet(source)
        columns = [c for i in structural if i.source == source for c in i.columns.values()]
        missing = sorted(set(columns) - set(df.columns))
        if missing:
            raise ValueError(f"Case {case.name!r}: {source.name} is missing columns {missing}")
        frames.append(df[KEY_COLUMNS + columns])
    df = reduce(lambda a, b: a.merge(b, on=KEY_COLUMNS, how="inner"), frames)
    df = df.sort_values(KEY_COLUMNS).reset_index(drop=True)

    perceived = [
        c for i in case.indicators if isinstance(i, PerceivedIndicator) for c in i.columns.values()
    ]
    if perceived:
        source = PerceivedIndicator.source
        survey = pd.read_parquet(source).set_index("category").loc[case.survey_category]
        missing = sorted(c for c in perceived if pd.isna(survey.get(c)))
        if missing:
            raise ValueError(f"Case {case.name!r}: {source.name} is missing columns {missing}")
        for column in perceived:
            df[column] = float(survey[column])

    population = pd.read_parquet(PathRegistry.POPULATION_BY_AREA)
    def of_group(group):
        keep = np.ones(len(population), dtype=bool)
        for axis, member in zip(RESIDENTS.axes, group):
            if member != member.TOTAL:
                column, labels = POPULATION_LABELS[axis]
                keep &= (population[column] == labels[member]).to_numpy()
        return population[keep]

    residents = pd.concat([
        of_group(group).groupby(KEY_COLUMNS)["residenti"].sum().rename(column)
        for group, column in RESIDENTS.columns.items()
    ], axis=1).reset_index()
    df = df.merge(residents, on=KEY_COLUMNS, how="left")
    # An (area, year) without population rows would silently weigh 0 in projections and
    # population-weighted means; a group without rows in a known (area, year) has 0 residents.
    total = RESIDENTS.columns[tuple(group.TOTAL for group in POPULATION.values())]
    missing = df.loc[df[total].isna(), KEY_COLUMNS]
    if not missing.empty:
        raise ValueError(
            f"Case {case.name!r}: {PathRegistry.POPULATION_BY_AREA.name} has no residents for "
            f"{len(missing)} (area, year) rows, e.g. {missing.head(5).values.tolist()}"
        )
    df = df.fillna(dict.fromkeys(RESIDENTS.columns.values(), 0))

    for indicator in structural:
        for group, column in indicator.columns.items():
            missing = df[column].isna()
            if not missing.any():
                continue
            members = dict(zip(indicator.axes, group))
            weight = df[RESIDENTS.columns[
                tuple(members.get(axis, POPULATION[axis].TOTAL) for axis in POPULATION_AXES)
            ]]
            for year in df.loc[missing, "anno"].unique():
                known = (df["anno"] == year) & ~missing & (weight > 0)
                if not known.any():
                    raise ValueError(f"Case {case.name!r}: {column} has no values in {year}")
                mean = np.average(df.loc[known, column], weights=weight[known])
                df.loc[missing & (df["anno"] == year), column] = mean
            logger.warning(
                "Case %r: %s missing in %d (area, year) rows, filled with the year's mean",
                case.name, column, missing.sum(),
            )
    return df


def group_array(df: pd.DataFrame, indicator: Indicator) -> np.ndarray:
    """``(area, *POPULATION_SHAPE)`` array of the indicator's columns, one per group, repeated on
    the group axes it is not measured on."""
    shape = tuple(len(POPULATION[a]) if a in indicator.axes else 1 for a in POPULATION_AXES)
    columns = [df[c].to_numpy(dtype=float) for c in indicator.columns.values()]
    array = np.stack(columns, axis=-1).reshape(len(df), *shape)
    return np.broadcast_to(array, (len(df), *POPULATION_SHAPE))


def indicator_array(case: Case, data: pd.DataFrame, year: str) -> np.ndarray:
    """``(area, indicator, *POPULATION_SHAPE)`` indicators of ``year``, one area per row of
    ``data``."""
    rows = data[data["anno"] == year]
    return np.stack([group_array(rows, i) for i in case.indicators], axis=1)


def zone_crosswalk(crosswalk: pd.DataFrame, od_zones: pd.DataFrame) -> pd.DataFrame:
    """``zone, area, weight`` rows; ``zone`` is the simulation zone index of the raw ``id_zone``."""
    columns = {"codice_area_statistica": "area", "id_zone": "zone", "perc_area_intersect": "weight"}
    missing = [c for c in columns if c not in crosswalk.columns]
    missing += [c for c in ("id_zone", "index") if c not in od_zones.columns]
    if missing:
        raise KeyError(f"Missing crosswalk columns: {missing}")

    # Last index wins for duplicated zone ids.
    id_to_index = od_zones.drop_duplicates("id_zone", keep="last").set_index("id_zone")["index"]
    zone = crosswalk["id_zone"].map(id_to_index)
    unmapped = crosswalk.loc[zone.isna(), "id_zone"].unique().tolist()
    if unmapped:
        raise ValueError(
            "Crosswalk contains raw zone ids that are not present in the simulation zones: "
            f"{unmapped[:10]}"
        )

    df = crosswalk[list(columns)].rename(columns=columns).assign(zone=zone).dropna()
    if df.empty:
        raise ValueError("Crosswalk is empty after dropping null rows.")
    if (df["weight"] < 0.0).any():
        raise ValueError("Crosswalk weights must be non-negative.")
    df = df.astype({"zone": int, "area": int, "weight": float})
    return df.groupby(["zone", "area"], as_index=False)["weight"].sum()


def projection_matrix(crosswalk: pd.DataFrame, zones: np.ndarray, areas: np.ndarray) -> np.ndarray:
    """``(zones, areas)`` weights; zones and areas without crosswalk rows get 0."""
    return (
        crosswalk.pivot_table(index="zone", columns="area", values="weight", aggfunc="sum")
        .reindex(index=zones, columns=areas)
        .fillna(0.0)
        .to_numpy()
    )
