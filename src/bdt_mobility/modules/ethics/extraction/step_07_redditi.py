"""Median and mean declared income per statistical area, by citizenship, sex and age band.

Built by modules/ethics/preparation/step_01_redditi_mediani and downloaded back by
step_00. Also writes the all-ages median income per sex x citizenship, one column per group of
the ethical `median_income` indicator.
"""
import pandas as pd

from bdt_mobility.extraction.platform.outputs import PlatformOutput
from bdt_mobility.modules.ethics.extraction.parameters import MAX_YEAR, MIN_YEAR
from bdt_mobility.utils.config import logging, logging_level
from bdt_mobility.utils.paths import PathRegistry
from bdt_mobility.utils.timing import timed

MAIN_OUTPUTS = [
    PlatformOutput("redditi_by_area", PathRegistry.REDDITI_BY_AREA, "table"),
    PlatformOutput("median_income_by_area", PathRegistry.MEDIAN_INCOME_BY_AREA, "table"),
]

TOTAL = "__TOTALE__"
# Column suffix -> redditi value; sex before citizenship, as POPULATION_AXES.
SEX = {"": TOTAL, "_male": "Maschile", "_female": "Femminile"}
CITIZENSHIP = {"": TOTAL, "_italiani": "Italiani", "_stranieri": "Stranieri"}

# The full citizenship x sex x age-band grid is kept.
COLUMNS = [
    "codice_area_statistica",
    "anno",
    "cittadinanza",
    "sesso",
    "fascia_anni",
    "reddito_mediano",
    "reddito_medio",
    "contribuenti",
    # Which territorial level and demographic category the value fell back to.
    "fonte_reddito_mediano",
    "livello_fallback_categoria",
]


def prepare_redditi(df: pd.DataFrame, min_year: str, max_year: str) -> pd.DataFrame:
    df = df[df["anno"].between(int(min_year), int(max_year))].copy()
    df["anno"] = df["anno"].astype(str)
    return df[COLUMNS].reset_index(drop=True)


def median_income_columns(df: pd.DataFrame) -> pd.DataFrame:
    """All-ages median income, one ``median_income{sex}{citizenship}`` column per group."""
    df = df[df["fascia_anni"] == TOTAL]
    columns = []
    for sex_suffix, sex in SEX.items():
        for citizenship_suffix, citizenship in CITIZENSHIP.items():
            rows = df[(df["sesso"] == sex) & (df["cittadinanza"] == citizenship)]
            columns.append(
                rows.set_index(["codice_area_statistica", "anno"])["reddito_mediano"]
                .rename(f"median_income{sex_suffix}{citizenship_suffix}")
            )
    return pd.concat(columns, axis=1).reset_index()


def main():
    logging.basicConfig(level=logging_level)
    with timed():
        logging.info("Loading median incomes")
        df = pd.read_parquet(PathRegistry.FRAGILITIES_REDDITI)

        df = prepare_redditi(
            df,
            min_year=MIN_YEAR,
            max_year=MAX_YEAR,
        )

        df.to_parquet(PathRegistry.REDDITI_BY_AREA)
        logging.info(f"Wrote {len(df)} rows of median income by area/citizenship/sex/age")

        df_columns = median_income_columns(df)
        df_columns.to_parquet(PathRegistry.MEDIAN_INCOME_BY_AREA)
        logging.info(f"Wrote {len(df_columns)} rows of median income columns")


if __name__ == "__main__":
    main()
