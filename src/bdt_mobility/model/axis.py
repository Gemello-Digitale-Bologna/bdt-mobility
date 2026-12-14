from enum import IntEnum

from civic_digital_twins.dt_model import (
    TIME_AXIS,
    Axis,
    DomainAxis,
    Index,
    SetType,
    SequenceType,
)

# Define the axis
ZONE_IN_AXIS = DomainAxis("internal zones", type=SetType())
ECL_AXIS = DomainAxis("euro class level", type=SequenceType())
ZONE_PT_AXIS = DomainAxis("public transport zones", type=SetType())
AREA_AXIS = DomainAxis("statistical areas", type=SetType())
# Population groups of the ethical model
GENDER_AXIS = DomainAxis("gender", type=SetType())
CITIZENSHIP_AXIS = DomainAxis("citizenship", type=SetType())
CARE_WINDOW_AXIS = DomainAxis("care windows", type=SetType())
FRAGILITY_THRESHOLD_AXIS = DomainAxis("fragility thresholds", type=SequenceType())
# (area, year) rows of several years, the history of a scale fixed in time
AREA_YEAR_AXIS = DomainAxis("statistical areas by year", type=SetType())
# Fragility groups of the behaviour model (income x minors x elderly flags)
FRAGILITY_GROUP_AXIS = DomainAxis("fragility groups", type=SetType())

# Positions on the population group axes; TOTAL is the total
class Gender(IntEnum):
    TOTAL = 0
    MALE = 1
    FEMALE = 2

class Citizenship(IntEnum):
    TOTAL = 0
    ITALIANI = 1
    STRANIERI = 2

# Enum of each population axis, in the order of the arrays
POPULATION: dict[Axis, type[IntEnum]] = {GENDER_AXIS: Gender, CITIZENSHIP_AXIS: Citizenship}
POPULATION_AXES: tuple[Axis, ...] = tuple(POPULATION)
POPULATION_SHAPE = tuple(len(e) for e in POPULATION.values())

# Define the new Index with dimension 1 along the axis
class ZoneInIndex(Index):
    FIXED_AXES = (ZONE_IN_AXIS,)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class EclIndex(Index):
    FIXED_AXES = (ECL_AXIS,)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class CareWindowIndex(Index):
    FIXED_AXES = (CARE_WINDOW_AXIS,)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class FragilityGroupIndex(Index):
    FIXED_AXES = (FRAGILITY_GROUP_AXIS,)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class ZonePtIndex(Index):
    FIXED_AXES = (ZONE_PT_AXIS,)
    def __init__(self, name, value):
        super().__init__(name, value, axes=self.FIXED_AXES)

# Define the new Index with dimension 2 along the axes
class ZoneInTimeseriesIndex(Index):
    FIXED_AXES = (ZONE_IN_AXIS, TIME_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class ZoneInEclIndex(Index):
    FIXED_AXES = (ZONE_IN_AXIS, ECL_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class TimeseriesEclIndex(Index):
    FIXED_AXES = (TIME_AXIS, ECL_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class ZonePtTimeseriesIndex(Index):
    FIXED_AXES = (ZONE_PT_AXIS, TIME_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class ZonePtEclIndex(Index):
    FIXED_AXES = (ZONE_PT_AXIS, ECL_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class FragilityGroupTimeseriesIndex(Index):
    FIXED_AXES = (FRAGILITY_GROUP_AXIS, TIME_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

# Define the new Index with dimension 3 along the axes
class FragilityGroupZonePtTimeseriesIndex(Index):
    FIXED_AXES = (FRAGILITY_GROUP_AXIS, ZONE_PT_AXIS, TIME_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class FragilityGroupTimeseriesEclIndex(Index):
    FIXED_AXES = (FRAGILITY_GROUP_AXIS, TIME_AXIS, ECL_AXIS)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

# Ethical model: a group is one label on each of POPULATION_AXES
class AreaGroupIndex(Index):
    FIXED_AXES = (AREA_AXIS, *POPULATION_AXES)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)

class ZoneInGroupIndex(Index):
    FIXED_AXES = (ZONE_IN_AXIS, *POPULATION_AXES)
    def __init__(self, name, value=None):
        super().__init__(name, value, axes=self.FIXED_AXES)
