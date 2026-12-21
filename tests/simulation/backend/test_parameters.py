"""Parameter schema and override validation, on the real indexes without data."""

from __future__ import annotations

import pytest

from bdt_mobility.simulation.backend.errors import InvalidParameters
from bdt_mobility.simulation.backend.parameters import (
    build_parameter_schema,
    parameter_indexes,
    validate_overrides,
    vector_slots,
)
from tests.fakes import CONFIG, fake_model

pytestmark = pytest.mark.unit

#: The parameter names are a public contract (API, saved parameter sets): renaming an
#: index in ``bdt_mobility.model.config_vars`` must be a deliberate, visible change.
PINNED_NAMES = [
    "start time",
    "end time",
    "exempted vehicles %",
    *[f"cost per euro level[{e}]" for e in range(7)],
    "cost 50% threshold",
    "anticipation 50% likelihood",
    "postponement 50% likelihood",
    "anticipation distribution 50% threshold",
    "postponement distribution 50% threshold",
    "modification of the actual frequency of the PT",
    "modification of the actual capillarity of the PT",
    "modification of the actual cost of the PT",
    "modification of the actual time difference of the PT",
    "importance level of capillarity of the pt",
    "importance level of frequency per stop of the pt",
    "importance level of the cost of the pt",
    "importance level of the time difference of the car and pt",
]


@pytest.fixture
def model():
    return fake_model()


@pytest.fixture
def spec_map(model):
    return {s.name: s for s in build_parameter_schema(model, CONFIG)}


def test_parameter_names_are_pinned(model):
    assert [s.name for s in build_parameter_schema(model, CONFIG)] == PINNED_NAMES


def test_schema_groups_and_defaults(model):
    schema = build_parameter_schema(model, CONFIG)
    start = schema[0]
    assert start.unit == "time" and start.default == 27000.0 and start.step == 900.0
    cost = next(s for s in schema if s.name == "cost 50% threshold")
    assert cost.kind == "distribution" and cost.default_range == (4.0, 11.0)
    assert cost.distribution_family == "uniform"
    # one group label per contiguous block
    groups = [s.group for s in schema]
    assert groups == sorted(groups, key=groups.index)


def test_index_map_matches_schema(model):
    schema = build_parameter_schema(model, CONFIG)
    index_map = parameter_indexes(model, CONFIG)
    assert list(index_map) == [s.name for s in schema]
    assert all(index_map[s.name].name == s.name for s in schema)
    assert index_map["cost per euro level[2]"] is model.I_P_cost[2]


def test_defaults_within_published_ranges(spec_map):
    """The dashboard sends every default on its first run: they must all validate."""
    defaults = {s.name: list(s.default_range) if s.kind == "distribution" else s.default
                for s in spec_map.values()}
    validate_overrides(defaults, spec_map)


def test_schema_labels_follow_language(model):
    it = build_parameter_schema(model, CONFIG, "it")
    en = build_parameter_schema(model, CONFIG, "en")
    assert it[3].label == "Costo ingresso Euro 0 (in €)"
    assert en[3].label == "Ticket cost Euro 0 (in €)"
    assert [s.name for s in it] == [s.name for s in en]


@pytest.mark.parametrize(("config", "absent"), [
    ({"time_shift_strategy": "fixed", "modal_shift_option": "lpt"},
     "anticipation distribution 50% threshold"),
    ({"time_shift_strategy": "flexible", "modal_shift_option": "no"},
     "importance level of capillarity of the pt"),
    ({"time_shift_strategy": "flexible", "modal_shift_option": "active"},
     "importance level of capillarity of the pt"),
])
def test_schema_conditional_parameters(model, config, absent):
    assert absent not in {s.name for s in build_parameter_schema(model, config)}
    assert absent not in parameter_indexes(model, config)


def test_validate_accepts_good_input(spec_map):
    validate_overrides({}, spec_map)
    validate_overrides({"start time": 28800, "cost per euro level[2]": 7.5,
                        "cost 50% threshold": [5, 9]}, spec_map)
    # bounds included; an end time before the start time is accepted
    validate_overrides({"exempted vehicles %": 1.0, "cost 50% threshold": [0, 0],
                        "start time": 72000, "end time": 3600}, spec_map)


@pytest.mark.parametrize(("overrides", "message"), [
    ({"nope": 1.0}, "Unknown parameters"),
    ({"start time": "8:00"}, "expected a number"),
    ({"start time": True}, "expected a number"),
    ({"start time": float("nan")}, "finite"),
    ({"cost 50% threshold": 5.0}, r"\[lo, hi\]"),
    ({"cost 50% threshold": [9, 5]}, "lo must not exceed hi"),
    ({"exempted vehicles %": 5}, "outside"),
    ({"cost per euro level[0]": -1}, "outside"),
    ({"start time": 86400}, "outside"),
    ({"cost 50% threshold": [5, 20]}, "outside"),
    ({"importance level of frequency per stop of the pt": 0.5}, "outside"),
])
def test_validate_rejects_bad_input(spec_map, overrides, message):
    with pytest.raises(InvalidParameters, match=message):
        validate_overrides(overrides, spec_map)


def test_ethics_parameters_only_with_ethics(model):
    names = [s.name for s in build_parameter_schema(model, {**CONFIG, "enable_ethics": True})]
    assert names[:len(PINNED_NAMES)] == PINNED_NAMES
    assert names[len(PINNED_NAMES)] == "ethical k_scale"
    assert "sensibility minors care_load" in names
    assert not any(n.startswith("sensibility") for n in PINNED_NAMES)


def test_sensibility_slots_point_into_the_case_weights(model):
    from bdt_mobility.modules.ethics.model import MINORS

    config = {**CONFIG, "enable_ethics": True}
    spec_map = {s.name: s for s in build_parameter_schema(model, config)}
    vector, position = vector_slots(model, config)["sensibility minors care_load"]
    assert vector is model.inputs.i_e_sensibility_weights_minors
    assert MINORS.labels[position] == "care_load"
    assert spec_map["sensibility minors care_load"].default == vector.concrete_default[position]
    assert "sensibility minors care_load" not in vector_slots(model, CONFIG)
