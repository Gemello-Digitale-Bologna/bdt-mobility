"""Fragility groups of the transport behaviour: one flag per case, one weight per group among the ZOI drivers."""

from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd
from scipy.stats import norm

from bdt_mobility.utils.paths import PathRegistry

from .cases import FAMILY_STRUCTURE, FRAGILITY
from .utils.data_loader import KEY_COLUMNS

GROUP_CASES = ("income", "minors", "elderly")

# (partial, column) giving each case's share per area; change a column here to swap the indicator.
GROUP_INDICATORS = {
    # Families below 60% of the median income.
    "income": (FRAGILITY, "perfam_r60"),
    # Families with a child under 14: the ones driven to school (14-17 travel alone).
    "minors": (FAMILY_STRUCTURE, "perc_family_minors_14y"),
    # Share of the 65+ in high health fragility; rescaled to residents in group_shares.
    # ASSUMPTION: one fragile elderly ≈ one household with unavoidable care trips.
    "elderly": (FRAGILITY, "perfragsan"),
}

# perfam_r60 threshold: 13,002 € equivalent income per capita, 60% of the city median.
INCOME_THRESHOLD = 13002.0
CITY_MEDIAN_INCOME = INCOME_THRESHOLD / 0.6

# Flags per group, in axis order; the first (all False) is the non-fragile citizen.
GROUP_FLAGS: tuple[tuple[bool, ...], ...] = tuple(product((False, True), repeat=len(GROUP_CASES)))
GROUP_LABELS: tuple[str, ...] = tuple(
    "+".join(c for c, f in zip(GROUP_CASES, flags) if f) or "non_fragile" for flags in GROUP_FLAGS
)
NON_FRAGILE_WEIGHTS = np.eye(len(GROUP_FLAGS))[0]


def group_flag(case: str) -> np.ndarray:
    """0/1 per group: whether the group has the fragility of ``case``."""
    return np.array([float(flags[GROUP_CASES.index(case)]) for flags in GROUP_FLAGS])


def group_shares(year: str) -> pd.DataFrame:
    """One row per area of ``year``: case shares of residents, residents and median income; areas missing one dropped."""
    population = pd.read_parquet(PathRegistry.POPULATION_BY_AREA)
    population["anno"] = population["anno"].astype(str).str[:4]
    population["over_65"] = population["residenti"].where(population["eta_grandi"] == "65 e oltre", 0)
    df = population.groupby(KEY_COLUMNS, as_index=False)[["residenti", "over_65"]].sum()
    for case, (source, column) in GROUP_INDICATORS.items():
        partial = pd.read_parquet(source)[KEY_COLUMNS + [column]].rename(columns={column: case})
        partial["anno"] = partial["anno"].astype(str).str[:4]
        df = df.merge(partial, on=KEY_COLUMNS, how="left")
    income = pd.read_parquet(FRAGILITY)[KEY_COLUMNS + ["rmpe_fam"]]
    income["anno"] = income["anno"].astype(str).str[:4]
    df = df.merge(income, on=KEY_COLUMNS, how="left")
    df["elderly"] = df["elderly"] * df["over_65"] / df["residenti"]
    return df[df["anno"] == str(year)].dropna().reset_index(drop=True)


def cell_probabilities(shares: pd.DataFrame) -> np.ndarray:
    """``(areas, groups)``: share of each group in each area, flags independent within an area."""
    cells = np.ones((len(shares), len(GROUP_FLAGS)))
    for g, flags in enumerate(GROUP_FLAGS):
        for case, flag in zip(GROUP_CASES, flags):
            s = shares[case].to_numpy(dtype=float)
            cells[:, g] *= s if flag else 1 - s
    return cells


def group_weights(shares: pd.DataFrame) -> np.ndarray:
    """Weight of each group: flags independent within an area, residents-weighted over areas."""
    # ASSUMPTION: residents stand in for ZOI drivers (residents ≠ drivers) and for families.
    population = shares["residenti"].to_numpy(dtype=float)
    return population @ cell_probabilities(shares) / population.sum()


def _resident_rows(shares: pd.DataFrame, crosswalk: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """Areas by code, the crosswalk rows of the areas with data, and the residents of each row
    (area residents × share of the area's surface in the zone)."""
    areas = shares.set_index("codice_area_statistica")
    rows = crosswalk[crosswalk["area"].isin(areas.index)]
    residents = rows["weight"].to_numpy(dtype=float) * areas.loc[rows["area"], "residenti"].to_numpy(dtype=float)
    return areas, rows, residents


def zone_group_weights(
    shares: pd.DataFrame, crosswalk: pd.DataFrame, origins: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    """Group weights of each origin zone's drivers ``(zones, groups)`` and each zone's covered share."""
    # ASSUMPTION: residents uniform over each area's surface; drivers have their residents' make-up;
    # the part of a zone outside the statistical areas has the city-wide make-up.
    areas, rows, residents = _resident_rows(shares, crosswalk)
    cells = pd.DataFrame(cell_probabilities(shares), index=areas.index)
    zone_residents = pd.Series(residents, index=rows["zone"].to_numpy()).groupby(level=0).sum()
    zone_cells = (
        pd.DataFrame(cells.loc[rows["area"]].to_numpy() * residents[:, None], index=rows["zone"].to_numpy())
        .groupby(level=0).sum()
        .div(zone_residents, axis=0)
        .dropna()
    )

    city = group_weights(shares)
    zones = origins["zone"].to_numpy()
    covered = origins["covered"].clip(0, 1).to_numpy(dtype=float) * np.isin(zones, zone_cells.index)
    own = zone_cells.reindex(zones).fillna(0.0).to_numpy()
    return covered[:, None] * own + (1 - covered)[:, None] * city, covered


def driver_group_weights(
    shares: pd.DataFrame, crosswalk: pd.DataFrame, origins: pd.DataFrame
) -> tuple[np.ndarray, float]:
    """Group weights of the drivers, each origin zone by its ``flow``, and the share covered by area data."""
    per_zone, covered = zone_group_weights(shares, crosswalk, origins)
    flow = origins["flow"].to_numpy(dtype=float)
    return flow @ per_zone / flow.sum(), float(flow @ covered / flow.sum())


def area_origin_shares(shares: pd.DataFrame, crosswalk: pd.DataFrame, origins: pd.DataFrame) -> np.ndarray:
    """Share of the drivers' flow from each origin zone sent by each area's residents, ``(areas, zones)``."""
    # A[a, o] = p_o c_o R_a x_oa / Σ_a' R_a' x_oa'; A.sum() is the covered share
    areas, rows, residents = _resident_rows(shares, crosswalk)
    zones = origins["zone"].to_numpy()
    flow = origins["flow"].to_numpy(dtype=float)
    covered = origins["covered"].clip(0, 1).to_numpy(dtype=float)
    split = pd.DataFrame({"zone": rows["zone"].to_numpy(), "area": rows["area"].to_numpy(), "share": residents})
    split["share"] /= split.groupby("zone")["share"].transform("sum")
    matrix = (
        split.pivot_table(index="area", columns="zone", values="share", aggfunc="sum")
        .reindex(index=areas.index, columns=zones)
        .fillna(0.0)
        .to_numpy()
    )
    return matrix * (flow / flow.sum() * covered)


def income_ratio(shares: pd.DataFrame) -> float:
    """Mean income of the income-fragile relative to the city median."""
    # ASSUMPTION: lognormal income per area, fitted on its median and its share below the threshold.
    share, median = shares["income"].to_numpy(dtype=float), shares["rmpe_fam"].to_numpy(dtype=float)
    z = norm.ppf(share)
    sigma = np.log(INCOME_THRESHOLD / median) / z
    ok = sigma > 0
    z, sigma, share, median = z[ok], sigma[ok], share[ok], median[ok]
    # E[X | X < threshold] of a lognormal
    mean_below = median * np.exp(sigma**2 / 2) * norm.cdf(z - sigma) / share
    fragile = shares["residenti"].to_numpy(dtype=float)[ok] * share
    return float((mean_below * fragile).sum() / fragile.sum() / CITY_MEDIAN_INCOME)

