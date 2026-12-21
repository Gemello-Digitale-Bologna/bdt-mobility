"""Fragility index per statistical area, as published.

The percent-to-ratio conversion only.
"""
from bdt_mobility.extraction.platform.outputs import PlatformOutput
from bdt_mobility.modules.ethics.extraction.common import convert_percent_to_ratio
from bdt_mobility.modules.ethics.extraction.parameters import MAX_YEAR, MIN_YEAR
from bdt_mobility.utils import data_reader
from bdt_mobility.utils.config import logging, logging_level
from bdt_mobility.utils.paths import PathRegistry
from bdt_mobility.utils.timing import timed

MAIN_OUTPUTS = [
    PlatformOutput("fragility_index_by_area", PathRegistry.FRAGILITY_INDEX_BY_AREA, "table"),
]

# Published as 0-100, consumed as 0-1 ratios. The other columns are index numbers or counts.
PERCENT_COLUMNS = (
    "ultra80",
    "soli_65",
    "perfragsan",
    "minori1gen",
    "peraffit",
    "perfam_r60",
    "bil",
    # Unused so far; converted to keep the table consistent.
    "stra_0_19",
    "imem_stra",
)

def prepare_fragility_index(df):
    df = df.copy()
    present = [c for c in PERCENT_COLUMNS if c in df.columns]
    df[present] = convert_percent_to_ratio(df[present], exclude=())
    return df


def main():
    logging.basicConfig(level=logging_level)
    with timed():
        logging.info("Loading the fragility index")
        df = data_reader.open_data(
            PathRegistry.FRAGILITIES_STRUC_FRAGILITY,
            min_year=MIN_YEAR,
            max_year=MAX_YEAR,
        )

        logging.info("Converting percentages to ratios")
        df = prepare_fragility_index(df)

        df.to_parquet(PathRegistry.FRAGILITY_INDEX_BY_AREA)
        logging.info(f"Wrote {len(df)} rows of raw fragility index values")


if __name__ == "__main__":
    main()
