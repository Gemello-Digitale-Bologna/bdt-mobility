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


def _with_groups() -> MobilityModelOutput:
    out = _output()
    out.group_kpis = {"case": {"income": {"Base inflow [veh/day]": 100}}}
    out.income_ratio = 0.375
    values = {"11": 0.2, "12": float("nan")}
    out.ethics_areas = {"income": {"total/total": {"column": "area", "values": values}}}
    out.flagged_areas = [11]
    out.attributed_share = 0.39
    return out


def test_fragility_group_fields_round_trip():
    out = _with_groups()
    back = MobilityModelOutput.from_dict(json.loads(json.dumps(out.to_dict())))
    plain = back.to_output()
    assert plain.group_kpis == out.group_kpis and plain.income_ratio == 0.375
    values = plain.ethics_areas["income"]["total/total"].values
    assert values[11] == 0.2 and np.isnan(values[12])  # area codes back to int
    assert plain.flagged_areas == [11] and plain.attributed_share == 0.39


def test_fragility_group_fields_default_to_none():
    plain = _output().to_output()
    fields = (plain.group_kpis, plain.ethics_areas, plain.flagged_areas, plain.attributed_share)
    assert all(f is None for f in fields)


def test_area_reliability():
    from bdt_mobility.simulation.backend.evaluator import area_reliability

    exposure = np.array([0.0, 0.1, 0.2, 0.3, 1.5] + [0.2] * 15)
    exposed, flagged = area_reliability(exposure)
    assert exposed.tolist() == [False] + [True] * 19
    # more trips than residents, or top 10% of the exposed areas
    assert flagged[4] and not flagged[0] and not flagged[1]
    assert not area_reliability(np.zeros(3))[1].any()


def test_backend_reads_the_areas_once(monkeypatch):
    import geopandas as gpd

    from bdt_mobility.simulation.backend import backend

    calls = []
    monkeypatch.setattr(backend, "load_areas", lambda: calls.append(1) or gpd.GeoDataFrame())
    b = backend.MobilityBackend.__new__(backend.MobilityBackend)
    b.areas(), b.areas()
    assert len(calls) == 1
