"""How cases and indicators are modelled; the declared ones are in ``model/cases.py``.

Two kinds of indicator, by modelling rule:
- structural: measured per area, read from an extraction partial; normalized by the technique
  the scenario picks; can weigh in the area vulnerability; not moved by the policy;
- perceived: city-wide survey answers; used as is; moved by the policy through their sensibility.
"""

from __future__ import annotations

from dataclasses import KW_ONLY, dataclass
from enum import IntEnum
from functools import cached_property
from itertools import product
from pathlib import Path
from typing import ClassVar

import numpy as np
from civic_digital_twins.dt_model import Axis, DomainAxis, Index, SetType

from bdt_mobility.model.axis import CITIZENSHIP_AXIS, GENDER_AXIS, POPULATION, POPULATION_AXES
from bdt_mobility.utils.paths import PathRegistry

# Group axes an indicator is measured on, in the order of POPULATION_AXES.
BY_GENDER = (GENDER_AXIS,)
BY_GENDER_AND_CITIZENSHIP = (GENDER_AXIS, CITIZENSHIP_AXIS)


@dataclass(frozen=True)
class Indicator:
    # Column prefix; the column of a group is `name` + `_member` for each member other than
    # TOTAL.
    name: str
    _: KW_ONLY
    # mpi = Σ mpi_weight · normalized indicator. Weights of a case sum to 1.
    mpi_weight: float
    # Group axes it is measured on; on the others every group reads the same value.
    axes: tuple[Axis, ...] = ()

    def __post_init__(self):
        if self.axes != tuple(a for a in POPULATION_AXES if a in self.axes):
            raise ValueError(f"{self.name}: axes must be POPULATION_AXES, in their order")

    @property
    def columns(self) -> dict[tuple[IntEnum, ...], str]:
        """Column of each group over ``axes``: ``(FEMALE, TOTAL)`` -> ``name_female``."""
        return {
            group: self.name + "".join(f"_{g.name.lower()}" for g in group if g != 0)
            for group in product(*(POPULATION[a] for a in self.axes))
        }


@dataclass(frozen=True)
class StructuralIndicator(Indicator):
    # Partial its columns are read from: one row per (area, year), one column per group.
    source: Path
    _: KW_ONLY
    # Weight in the area vulnerability v; 0 = not used.
    vulnerability: float = 0.0
    # Higher value = less fragile (income): the normalization sign is flipped.
    inverse: bool = False


@dataclass(frozen=True)
class PerceivedIndicator(Indicator):
    # step_01: one row per survey category, city-wide.
    source: ClassVar[Path] = PathRegistry.SURVEY_INDICATORS
    _: KW_ONLY
    # How much the policy effect moves it: x' = x · (1 + k · effect · sensibility · v), x the
    # normalized indicator.
    sensibility: float


@dataclass(frozen=True)
class Case:
    name: str
    indicators: tuple[Indicator, ...]
    # Row of the survey table its perceived columns are read from.
    survey_category: str

    def __post_init__(self):
        names = [i.name for i in self.indicators]
        if len(names) != len(set(names)):
            raise ValueError(f"Case {self.name!r}: duplicated indicators")

    @property
    def axis(self) -> DomainAxis:
        """Axis of the case's indicators; its labels are their names, in order."""
        return DomainAxis(f"{self.name} indicators", type=SetType())

    @property
    def labels(self) -> tuple[str, ...]:
        return tuple(i.name for i in self.indicators)

    @property
    def axes(self) -> tuple[Axis, ...]:
        """Group axes the indicators are measured on; the case is constant along the others."""
        return tuple(a for a in POPULATION_AXES if any(a in i.axes for i in self.indicators))

    # Weights over ``axis``, 0 where an indicator does not carry them. One Index per case, so a
    # scenario overrides the root input ``i_e_{kind}_weights_{case}`` it is passed as.
    @cached_property
    def mpi_weights(self) -> Index:
        return self._weights("mpi_weight")

    @cached_property
    def vulnerability_weights(self) -> Index:
        return self._weights("vulnerability")

    @cached_property
    def sensibility_weights(self) -> Index:
        return self._weights("sensibility")

    def _weights(self, field: str) -> Index:
        values = [getattr(i, field, 0.0) for i in self.indicators]
        return Index(f"{field} {self.name}", np.array(values), axes=(self.axis,))
