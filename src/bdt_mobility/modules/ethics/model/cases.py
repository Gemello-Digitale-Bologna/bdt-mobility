"""The declared cases: their indicators, where each one is read from and its weights.

The types are in ``utils/indicators.py``.
"""

from __future__ import annotations

from bdt_mobility.utils.paths import PathRegistry

from .utils.indicators import (
    BY_GENDER,
    BY_GENDER_AND_CITIZENSHIP,
    Case,
    PerceivedIndicator,
    StructuralIndicator,
)

# Partials a structural indicator is read from.
FRAGILITY = PathRegistry.FRAGILITY_INDEX_BY_AREA  # step_03
SOCIAL_SERVICES = PathRegistry.SOCIAL_SERVICES_BY_AREA  # step_05
FAMILY_STRUCTURE = PathRegistry.FAMILY_STRUCTURE_BY_AREA  # step_06
MEDIAN_INCOME = PathRegistry.MEDIAN_INCOME_BY_AREA  # step_07
FOREIGN_FAMILIES = PathRegistry.FOREIGN_FAMILIES_PERCENTAGES  # step_08

# Read by the ticket burden effect before normalization: the income of each group and the share
# of families exempt from the ticket.
TICKET_INCOME = StructuralIndicator(
    "median_income", MEDIAN_INCOME, mpi_weight=1 / 8, axes=BY_GENDER_AND_CITIZENSHIP, inverse=True
)
TICKET_EXEMPT = StructuralIndicator("perfam_r60", FRAGILITY, mpi_weight=1 / 8)

ELDERLY = Case(
    "elderly",
    (
        StructuralIndicator("ultra80", FRAGILITY, mpi_weight=1 / 8, vulnerability=0.20),
        StructuralIndicator("soli_65", FRAGILITY, mpi_weight=1 / 8, vulnerability=0.15),
        StructuralIndicator("perfragsan", FRAGILITY, mpi_weight=1 / 8, vulnerability=0.50),
        StructuralIndicator(
            "perc_elderly_soc_service", SOCIAL_SERVICES, mpi_weight=1 / 8, vulnerability=0.15
        ),
        PerceivedIndicator("care_load", mpi_weight=1 / 8, sensibility=1.0, axes=BY_GENDER),
        PerceivedIndicator("care_difficulty", mpi_weight=1 / 8, sensibility=0.8, axes=BY_GENDER),
        PerceivedIndicator("care_time", mpi_weight=1 / 8, sensibility=0.6, axes=BY_GENDER),
        PerceivedIndicator("care_on_their_own", mpi_weight=1 / 8, sensibility=0.9, axes=BY_GENDER),
    ),
    survey_category="elderly",
)

MINORS = Case(
    "minors",
    (
        StructuralIndicator("minori1gen", FRAGILITY, mpi_weight=1 / 8, vulnerability=0.30),
        # The 14y source records no citizenship.
        StructuralIndicator(
            "single_parents_14y", FAMILY_STRUCTURE, mpi_weight=1 / 8, vulnerability=0.10,
            axes=BY_GENDER,
        ),
        # Citizenship of the minors; rate among the families whose minors have that citizenship.
        StructuralIndicator(
            "single_parents_18y", FOREIGN_FAMILIES, mpi_weight=1 / 8, vulnerability=0.10,
            axes=BY_GENDER_AND_CITIZENSHIP,
        ),
        StructuralIndicator(
            "perc_family_minors_14y", FAMILY_STRUCTURE, mpi_weight=1 / 32, vulnerability=0.15
        ),
        StructuralIndicator(
            "perc_family_minors_18y", FAMILY_STRUCTURE, mpi_weight=1 / 32, vulnerability=0.10
        ),
        StructuralIndicator(
            "perc_minors_soc_service", SOCIAL_SERVICES, mpi_weight=2 / 32, vulnerability=0.05
        ),
        PerceivedIndicator("care_load", mpi_weight=1 / 6, sensibility=1.0, axes=BY_GENDER),
        PerceivedIndicator("care_difficulty", mpi_weight=1 / 6, sensibility=0.9, axes=BY_GENDER),
        PerceivedIndicator("care_on_their_own", mpi_weight=1 / 6, sensibility=0.8, axes=BY_GENDER),
    ),
    survey_category="minors",
)

INCOME = Case(
    "income",
    (
        StructuralIndicator("peraffit", FRAGILITY, mpi_weight=1 / 8),
        TICKET_EXEMPT,
        StructuralIndicator("bil", FRAGILITY, mpi_weight=1 / 8),
        TICKET_INCOME,
        PerceivedIndicator("struggle", mpi_weight=1 / 4, sensibility=0.40, axes=BY_GENDER),
        PerceivedIndicator("last_year", mpi_weight=1 / 8, sensibility=0.30, axes=BY_GENDER),
        PerceivedIndicator(
            "at_least_one_difficulty", mpi_weight=1 / 8, sensibility=0.25, axes=BY_GENDER
        ),
    ),
    survey_category="economic",
)

CASES: dict[str, Case] = {c.name: c for c in (ELDERLY, MINORS, INCOME)}
