"""Data-free stand-ins for ``MobilityBackend``, for unit tests of the API and adapters."""

from __future__ import annotations

from types import SimpleNamespace

import geopandas as gpd
import numpy as np
from civic_digital_twins.dt_model import Index
from shapely.geometry import box

from bdt_mobility.model import behavioral_params, ethical_params, policy_params
from bdt_mobility.simulation.backend.output import (
    EthicsData,
    EthicsMap,
    MetricSeries,
    MobilityOutput,
)
from bdt_mobility.simulation.backend.parameters import (
    build_parameter_schema,
    validate_overrides,
)
from bdt_mobility.simulation.backend.presentation import kpi_groups

N_ZONES = 3
N_AREAS = 2
N_STEPS = 288

CONFIG = {"time_shift_strategy": "flexible", "modal_shift_option": "lpt"}


def fake_model() -> SimpleNamespace:
    """The ``I_P_*`` / ``I_B_*`` attributes of ``MobilityModel``, with the real indexes.

    Same indexes as the model (from ``bdt_mobility.model.config_vars``), so the
    parameter names of the schema are the real ones.
    """
    p, b = policy_params, behavioral_params
    cost = p["i_p_cost"]
    return SimpleNamespace(
        I_P_start_time=p["i_p_start_time"],
        I_P_end_time=p["i_p_end_time"],
        I_P_fraction_exempted=p["i_p_fraction_exempted"],
        _I_P_cost_vector=cost,
        I_P_cost=[Index(f"{cost.name}[{e}]", cost.concrete_default[e])
                  for e in range(len(cost.concrete_default))],
        I_P_pt_frequency_modification=p["i_p_pt_frequency_modification"],
        I_P_pt_capillarity_modification=p["i_p_pt_capillarity_modification"],
        I_P_pt_cost_modification=p["i_p_pt_cost_modification"],
        I_P_pt_time_modification=p["i_p_pt_time_modification"],
        I_B_p50_cost=b["i_b_p50_cost"],
        I_B_p50_anticipating=b["i_b_p50_anticipating"],
        I_B_p50_postponing=b["i_b_p50_postponing"],
        I_B_p50_anticipation=b["i_b_p50_anticipation"],
        I_B_p50_postponement=b["i_b_p50_postponement"],
        I_B_pt_capillarity=b["i_b_pt_capillarity"],
        I_B_pt_frequency=b["i_b_pt_frequency"],
        I_B_pt_cost=b["i_b_pt_cost"],
        I_B_pt_time=b["i_b_pt_time"],
        inputs=SimpleNamespace(**ethical_params),
    )


def fake_output(scale: float = 1.0, ethics: bool = True) -> MobilityOutput:
    t = np.linspace(0.0, 2 * np.pi, N_STEPS)
    zone = np.vstack([(z + 1) * (60 + 40 * np.sin(t)) for z in range(N_ZONES)])
    series = {
        m: MetricSeries(base=zone.sum(axis=0), modified=scale * zone.sum(axis=0),
                        base_zone=zone, modified_zone=scale * zone)
        for m in ("inflow", "traffic", "emissions")
    }
    # every KPI of ``compute_kpis``, the modified ones scaled like the series
    kpis = {
        "Base inflow [veh/day]": 178696, "Modified inflow [veh/day]": round(139893 * scale),
        "Inflow difference [veh/day]": round(139893 * scale) - 178696,
        "Mode-shifted inflow [veh/day]": 11515, "Time-shifted inflow [veh/day]": 6047,
        "Lost inflow [veh/day]": 27278,
        "Base traffic [max veh]": 15095, "Modified traffic [max veh]": round(13791 * scale),
        "Traffic difference [max veh]": round(13791 * scale) - 15095,
        "Paying inflow [veh/day]": 70885, "Average cost [€/day]": 3.91 * scale,
        "Collected fees [€/day]": 277301.89,
        "Base emissions [NOx gr/day]": 1072659, "Emissions [NOx gr/day]": round(993850 * scale),
        "Emissions difference [NOx gr/day]": round(993850 * scale) - 1072659,
    }
    maps = data = None
    if ethics:
        maps = {"elderly": {"total/total": EthicsMap("I_delta_MPI_elderly",
                                                     {0: 0.1, 1: float("nan"), 2: -0.2})}}
        # zone 1 not covered; area 1 crosses a threshold with the policy
        data = {"elderly": EthicsData(
            thresholds=[1.0, 2.0, 3.0, 4.0],
            areas={"total/total": {
                "baseline": EthicsMap("baseline", {0: 1.5, 1: 2.9}),
                "modified": EthicsMap("modified", {0: 1.5, 1: 3.1}),
                "baseline_level": EthicsMap("baseline levels", {0: 1.0, 1: 2.0}),
                "modified_level": EthicsMap("modified levels", {0: 1.0, 1: 3.0}),
                "residents": EthicsMap("residents", {0: 100.0, 1: 50.0})}},
            zones={"total/total": {
                "baseline": EthicsMap("zone baseline", {0: 1.5, 2: 2.9}),
                "modified": EthicsMap("zone modified", {0: 1.6, 2: 2.7}),
                "baseline_level": EthicsMap("zone baseline levels", {0: 1.0, 2: 2.0}),
                "modified_level": EthicsMap("zone modified levels", {0: 1.0, 2: 2.0}),
                "residents": EthicsMap("zone residents", {0: 80.0, 2: 70.0})}},
        )}
    return MobilityOutput(series=series, kpis=kpis, ethics=maps, ethics_data=data)


class FakeBackend:
    """Same public contract as ``MobilityBackend``; evaluation is a cheap stub.

    ``evaluate`` validates overrides with the real ``validate_overrides``, and
    scales the modified series by ``exempted vehicles % / default`` so tests can
    see that overrides reach the backend.
    """

    def __init__(self, ethics: bool = True) -> None:
        self.model = fake_model()
        self.ethics_enabled = ethics
        self.calls: list[dict] = []
        self._spec_map = {s.name: s for s in build_parameter_schema(self.model, CONFIG)}

    def parameter_schema(self, lang="it"):
        return build_parameter_schema(self.model, CONFIG, lang)

    def schema(self, lang="it"):
        return {
            "metadata": {"kpi_groups": kpi_groups(lang), "ethics_enabled": self.ethics_enabled,
                         "ethical_year": 2023, "ensemble_size": 10,
                         "ethical_cases": {"elderly": []},
                         "ethical_axes": {"gender": ["total", "male", "female"],
                                          "citizenship": ["total", "italiani", "stranieri"]}},
            "indexes": self.parameter_schema(lang),
        }

    def zones(self) -> gpd.GeoDataFrame:
        return gpd.GeoDataFrame(
            {"index": list(range(N_ZONES)), "id_zone": [101, 102, 103],
             "name": ["Centro", "Nord", "Sud"],
             "geometry": [box(11.33 + 0.01 * z, 44.49, 11.34 + 0.01 * z, 44.50)
                          for z in range(N_ZONES)]},
            geometry="geometry", crs="EPSG:4326",
        )

    def areas(self) -> gpd.GeoDataFrame:
        return gpd.GeoDataFrame(
            {"index": list(range(N_AREAS)), "code": [10, 20], "name": ["Area A", "Area B"],
             "geometry": [box(11.33, 44.49 + 0.01 * a, 11.34, 44.50 + 0.01 * a)
                          for a in range(N_AREAS)]},
            geometry="geometry", crs="EPSG:4326",
        )

    def evaluate(self, param_overrides=None):
        param_overrides = dict(param_overrides or {})
        validate_overrides(param_overrides, self._spec_map)
        self.calls.append(param_overrides)
        scale = param_overrides.get("exempted vehicles %", 0.15) / 0.15
        return fake_output(scale, ethics=self.ethics_enabled)
