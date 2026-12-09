"""Quality-of-life survey values for the ethics module.

Parameter material only: no source data is read here. Indicator weights live in
``modules/ethics/model/cases.py``. Also writes the perceived indicators of the ethical
model: one row per category, one column per group, 0-100.
"""
import pandas as pd

from bdt_mobility.extraction.platform.outputs import PlatformOutput
from bdt_mobility.utils.config import logging, logging_level
from bdt_mobility.utils.paths import PathRegistry
from bdt_mobility.utils.timing import timed

MAIN_OUTPUTS = [
    PlatformOutput("quality_of_life_survey", PathRegistry.QUALITY_OF_LIFE_SURVEY, "table"),
    PlatformOutput("survey_indicators", PathRegistry.SURVEY_INDICATORS, "table"),
]

# Survey blocks of each category, summed (minors age bands), and the answer the others are
# given among (share of carers), which multiplies them to a share of everyone.
CATEGORIES = {
    "elderly": (("elderly",), "care_load"),
    "minors": (("minors_under6", "minors_6_17"), "care_load"),
    "economic": (("economic",), None),
}
GENDERS = ("male", "female")
SCALE = 100.0

# TODO: Import of quality of life survey directly from the source and insert it in the get_dataframe
dict_quality_of_life_survey = {
    "elderly":{
    "care_load": {
        "male": 0.062, #percentuale di persone che si prende cura di anziani
        "female": 0.098
    },
    "care_difficulty": {
        "male": 0.574, #percentuale di persone che ha risposto che la cura "pesante + molto pensante"
        "female": 0.665
    },
    "care_time": {
        "male": 0.36,   #percentuale di persone che se ne occupa quotidianamente
        "female": 0.558
    },
    "care_on_their_own": {
        "male": 0.255,   # percentuale persone che se ne occupano da sole
        "female": 0.423
    }},
    "minors_under6" : {"care_load": {
        "male": 0.069, #percentuale di persone che si prende cura di anziani
        "female": 0.092
    },
    "care_difficulty": {
        "male": 0.643, #percentuale di persone che ha risposto che la cura "pesante + molto pensante"
        "female": 0.666
    },
    "care_on_their_own": {
        "male": 0.239,   # percentuale persone che se ne occupano da da sola o per la maggior parte da sola
        "female": 0.573
    }},
    "minors_6_17" :{"care_load": {
        "male": 0.115, #percentuale di persone che si prende cura di anziani
        "female": 0.126
    },
    "care_difficulty": {
        "male": 0.606, #percentuale di persone che ha risposto che la cura "pesante + molto pensante"
        "female": 0.592
    },
    "care_on_their_own": {
        "male": 0.239,   # percentuale persone che se ne occupano da da sola o per la maggior parte da sola
        "female": 0.573
    }},
    "economic":{"struggle": {
        "male": 0.26, 
        "female": 0.328
    },
    "last_year": {
        "male": 0.338, 
        "female": 0.381
    },
    "at_least_one_difficulty": {
        "male": 0.361,   
        "female": 0.396
    }}}

def get_df_from_dict(data_dict: dict, column_names: list[str]) -> pd.DataFrame:
    """
    Convert a nested dictionary into a long-format DataFrame.

    Parameters
    ----------
    data_dict : dict
        Nested dictionary to flatten.
    column_names : list[str]
        Names of the hierarchical columns (excluding the value column).

    Returns
    -------
    pd.DataFrame
    """

    rows = []

    def unpack(d, keys):
        for k, v in d.items():
            if isinstance(v, dict):
                unpack(v, keys + [k])
            else:
                rows.append(keys + [k, v])

    unpack(data_dict, [])

    df = pd.DataFrame(rows)

    # assegna nomi colonne
    df.columns = column_names + ["value"]

    return df

def get_quality_of_life_survey_df(
    data_dict: dict
):
    df_quality_of_life = get_df_from_dict(
        data_dict,
        column_names=["category", "indicator", "gender"])
    df_quality_of_life['anno'] = '2023'
    return df_quality_of_life

def survey_indicator_columns(data_dict: dict) -> pd.DataFrame:
    """One row per category; ``indicator_{gender}`` columns and the total ``indicator``, the mean of
    the genders."""
    rows = []
    for category, (blocks, among) in CATEGORIES.items():
        row = {"category": category}
        for indicator in data_dict[blocks[0]]:
            per_gender = [
                sum(
                    data_dict[b][indicator][g]
                    if among is None or indicator == among
                    else data_dict[b][indicator][g] * data_dict[b][among][g]
                    for b in blocks
                )
                for g in GENDERS
            ]
            for g, value in zip(GENDERS, per_gender):
                row[f"{indicator}_{g}"] = SCALE * value
            row[indicator] = SCALE * sum(per_gender) / len(per_gender)
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    logging.basicConfig(level=logging_level)
    with timed():
        logging.info("Load and saving the data from dicts")
        df_quality_of_life_survey = get_quality_of_life_survey_df(data_dict=dict_quality_of_life_survey)
        df_quality_of_life_survey.to_parquet(PathRegistry.QUALITY_OF_LIFE_SURVEY)
        survey_indicator_columns(dict_quality_of_life_survey).to_parquet(PathRegistry.SURVEY_INDICATORS)
        logging.info("Reference tables written")


if __name__ == "__main__":
    main()
