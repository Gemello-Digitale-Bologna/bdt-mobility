"""`MobilityModelOutput`: CDT serialisation and conversion to the plain output (no data)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from bdt_mobility.simulation.backend.evaluator import MobilityModelOutput
from bdt_mobility.simulation.backend.output import METRICS

pytestmark = pytest.mark.unit


def _output() -> MobilityModelOutput:
    rng = np.random.default_rng(0)
    return MobilityModelOutput(
        base={m: rng.random(288) for m in METRICS},
        modified={m: rng.random(288) for m in METRICS},
        base_zone={m: rng.random((3, 288)) for m in METRICS},
        modified_zone={m: rng.random((3, 288)) for m in METRICS},
        kpis={"Base inflow [veh/day]": 178696, "Average cost [€/day]": 3.91},
        ethics={"elderly": {"total/total": {"column": "I_delta_MPI_elderly",
                                            "values": {"0": 0.1, "1": float("nan")}}}},
    )


def test_round_trip_through_json():
    out = _output()
    assert not out.is_resumable
    data = json.loads(json.dumps(out.to_dict()))
    assert "dt_model_version" in data and "_resume" not in data
    back = MobilityModelOutput.from_dict(data)
    for field in ("base", "modified", "base_zone", "modified_zone"):
        for m in METRICS:
            np.testing.assert_array_equal(getattr(back, field)[m], getattr(out, field)[m])
    assert back.kpis == out.kpis
    assert back.ethics["elderly"]["total/total"]["column"] == "I_delta_MPI_elderly"


def test_to_output():
    out = _output()
    plain = out.to_output()
    assert set(plain.series) == set(METRICS)
    np.testing.assert_array_equal(plain.series["traffic"].modified_zone,
                                  out.modified_zone["traffic"])
    assert plain.kpis == out.kpis
    values = plain.ethics["elderly"]["total/total"].values
    assert values[0] == 0.1 and np.isnan(values[1])  # zone keys back to int


def test_without_ethics():
    out = _output()
    out.ethics = None
    assert MobilityModelOutput.from_dict(out.to_dict()).to_output().ethics is None
