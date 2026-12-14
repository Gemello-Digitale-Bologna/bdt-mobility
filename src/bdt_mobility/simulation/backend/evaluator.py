"""`MobilityEvaluator` — the mobility model on the scenario-runner protocol of CDT.

:class:`MobilityEvaluator` subclasses
:class:`civic_digital_twins.dt_model.ModelEvaluator`: the evaluation lifecycle
(``evaluate``, ``start``/``extend``/``resume``, ``run_async``,
``get_index_diffs``, ...) comes from the library; this module provides the
model-specific parts — the parameter schema (:meth:`~MobilityEvaluator.input_schema`),
the engine functions (:attr:`~MobilityEvaluator.eval_functions`), the
construction of a :class:`~civic_digital_twins.dt_model.Scenario` from
name-keyed overrides (:meth:`~MobilityEvaluator.make_scenario`) and the
post-processing into :class:`MobilityModelOutput`.

:class:`MobilityModelOutput` is the library's :class:`ModelOutput` (``to_dict`` /
``from_dict``, resumable snapshots); :meth:`MobilityModelOutput.to_output`
turns it into the dependency-free :class:`~.output.MobilityOutput` used by the
REST API and the dashboard.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import product
from typing import Any

import numpy as np
from civic_digital_twins.dt_model import (
    EvaluationResult,
    ModelEvaluator,
    ModelOutput,
    Scenario,
    build_scenario,
)

from bdt_mobility.model import (
    MOBILITY_FUNCTIONS,
    MobilityModel,
    compute_group_kpis,
    compute_kpis,
    fold_cost_overrides,
)
from bdt_mobility.model.axis import POPULATION
from bdt_mobility.modules.ethics.model import CASES, delta_mpi_map, group_values
from bdt_mobility.simulation.backend.output import (
    GROUP_VIEWS,
    METRICS,
    EthicsMap,
    MetricSeries,
    MobilityOutput,
    ethics_group,
)
from bdt_mobility.simulation.backend.parameters import (
    MobilityParameterMeta,
    build_parameter_schema,
    parameter_indexes,
    validate_overrides,
)

__all__ = ["MobilityEvaluator", "MobilityModelOutput"]


def _plain(value: Any) -> Any:
    """numpy scalar -> Python scalar (JSON-serialisable)."""
    return value.item() if isinstance(value, np.generic) else value


def area_reliability(exposure: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per area: exposed (sends drivers into the ZOI) and flagged (more trips than residents, or
    in the top 10% of the exposed)."""
    exposure = np.asarray(exposure, dtype=float)
    exposed = exposure > 0
    if not exposed.any():
        return exposed, exposed
    return exposed, exposed & ((exposure > 1.0) | (exposure > np.quantile(exposure[exposed], 0.9)))


def _case_groups(case) -> list[tuple[str, dict]]:
    """``(key, {axis name: group})`` of the case's groups, total on the axes it does not carry."""
    axes = [list(e) if a in case.axes else [e.TOTAL] for a, e in POPULATION.items()]
    return [
        (ethics_group(*(g.name.lower() for g in groups)),
         {a.name: g for a, g in zip(POPULATION, groups)})
        for groups in product(*axes)
    ]


def _maps(maps: dict | None) -> dict[str, dict[str, EthicsMap]] | None:
    """``{case: {group: {"column", "values"}}}`` (string keys) -> ``EthicsMap`` with int keys."""
    return None if maps is None else {
        case: {
            group: EthicsMap(column=m["column"],
                             values={int(k): float(v) for k, v in m["values"].items()})
            for group, m in by_group.items()
        }
        for case, by_group in maps.items()
    }


@dataclass(eq=False)
class MobilityModelOutput(ModelOutput):
    """Output of one evaluation, as a CDT :class:`ModelOutput`.

    Flat fields, so that the library's default ``to_dict`` / ``from_dict``
    apply: ``base``, ``modified`` (totals, ``(T,)``), ``base_zone``,
    ``modified_zone`` (per zone, ``(Z, T)``) are keyed by metric; ``ethics``
    is ``{case: {group: {"column": str, "values": {zone: value}}}}`` (zone
    keys as strings, NaN = no value) or ``None``; the fragility-group fields as in
    :class:`~.output.MobilityOutput`, ``ethics_areas`` shaped as ``ethics``.
    """

    base: dict[str, np.ndarray]
    modified: dict[str, np.ndarray]
    base_zone: dict[str, np.ndarray]
    modified_zone: dict[str, np.ndarray]
    kpis: dict[str, Any]
    ethics: dict[str, dict[str, dict[str, Any]]] | None = None
    group_kpis: dict[str, dict[str, dict[str, Any]]] | None = None
    income_ratio: float | None = None
    ethics_areas: dict[str, dict[str, dict[str, Any]]] | None = None
    flagged_areas: list[int] | None = None
    attributed_share: float | None = None

    def __post_init__(self) -> None:
        ModelOutput.__init__(self)

    def to_output(self) -> MobilityOutput:
        """The dependency-free view used by the REST API and the dashboard."""
        return MobilityOutput(
            series={
                metric: MetricSeries(self.base[metric], self.modified[metric],
                                     self.base_zone[metric], self.modified_zone[metric])
                for metric in self.base
            },
            kpis=dict(self.kpis),
            ethics=_maps(self.ethics),
            group_kpis=self.group_kpis,
            income_ratio=self.income_ratio,
            ethics_areas=_maps(self.ethics_areas),
            flagged_areas=(None if self.flagged_areas is None
                           else [int(a) for a in self.flagged_areas]),
            attributed_share=self.attributed_share,
        )


class MobilityEvaluator(ModelEvaluator[MobilityModel, MobilityModelOutput]):
    """Scenario evaluator of the mobility model.

    Parameters
    ----------
    model :
        The model to evaluate.
    config_params :
        Its configuration: which behavioural parameters are tunable, and
        whether the ethics outputs are extracted (``enable_ethics``).
    """

    def __init__(self, model: MobilityModel, config_params: Mapping[str, Any]) -> None:
        super().__init__(model)
        # CDT saves resumable runs keyed by index name (and get_model_values
        # returns a name-keyed dict): a duplicate name would silently lose values.
        names = Counter(index.name for index in model.indexes)
        duplicates = sorted(name for name, count in names.items() if count > 1)
        if duplicates:
            raise ValueError(f"Duplicate index names in the model: {duplicates[:5]}")
        self._config_params = dict(config_params)
        self._spec_map = {s.name: s for s in build_parameter_schema(model, self._config_params)}
        self._index_map = parameter_indexes(model, self._config_params)
        self._cost_names = {index.name for index in model.I_P_cost}

    @property
    def ethics_enabled(self) -> bool:
        return bool(self._config_params.get("enable_ethics"))

    @property
    def groups_enabled(self) -> bool:
        return bool(self._config_params.get("fragility_groups"))

    def input_schema(self) -> dict[str, MobilityParameterMeta]:
        """``{index name: parameter metadata}`` of the tunable parameters (labels in Italian)."""
        return dict(self._spec_map)

    @property
    def eval_functions(self):
        return MOBILITY_FUNCTIONS

    def make_scenario(self, param_overrides: Mapping[str, Any] | None = None) -> Scenario:
        """Build the :class:`Scenario` of name-keyed overrides (see :meth:`input_schema`).

        Overrides are validated first (``build_scenario`` would silently drop
        unknown names). The per-euro-class ticket costs are not indexes of the
        model, only views of its cost vector: they are folded into one
        override of the vector instead of going through ``build_scenario``.

        Raises
        ------
        InvalidParameters
            On an unknown parameter name or a malformed or out-of-range value.
        """
        param_overrides = dict(param_overrides or {})
        validate_overrides(param_overrides, self._spec_map)
        costs = {self._index_map[name]: float(param_overrides.pop(name))
                 for name in list(param_overrides) if name in self._cost_names}
        scenario = build_scenario(self._model, param_overrides, self._index_map, self._spec_map)
        if not costs:
            return scenario
        overrides = {**scenario.overrides, **fold_cost_overrides(self._model, costs)}
        return Scenario(self._model, overrides=overrides)

    def post_process(self, scenario: Scenario, result: EvaluationResult) -> MobilityModelOutput:
        """Expected values of the series, the KPIs and (if enabled) the ethics and group outputs."""
        m = self._model

        def ev(index) -> np.ndarray:
            return np.asarray(result.expected_value(index), dtype=float)

        indexes = {
            "inflow": (m.TS_inflow, m.I_modified_inflow,
                       m.TS_inflow_zone, m.I_modified_inflow_zone),
            "traffic": (m.I_traffic, m.I_modified_traffic,
                        m.TS_traffic_zone, m.I_modified_traffic_zone),
            "emissions": (m.I_emissions, m.I_modified_emissions,
                          m.I_emissions_zone, m.I_modified_emissions_zone),
        }
        assert tuple(indexes) == METRICS

        ethics = None
        if self.ethics_enabled:
            ethics = {}
            for name, case in CASES.items():
                delta_mpi = m.ethical.outputs.delta_mpi[name]
                covered = m.ethical.outputs.covered[name]
                ethics[name] = {}
                for key, group in _case_groups(case):
                    values = delta_mpi_map(result, delta_mpi, covered, m.in_zones, **group)
                    ethics[name][key] = {
                        "column": delta_mpi.name,
                        "values": {str(int(z)): float(v) for z, v in values.items()},
                    }

        groups = {}
        if self.groups_enabled:
            groups["group_kpis"] = {
                view: {row: {k: _plain(v) for k, v in kpis.items()}
                       for row, kpis in compute_group_kpis(m, result, by=view).items()}
                for view in GROUP_VIEWS
            }
            groups["income_ratio"] = float(ev(m.inputs.i_b_income_ratio))
        if self.groups_enabled and self.ethics_enabled:
            exposed, flagged = area_reliability(ev(m.expose.area_outcomes["exposure"]))
            areas = [str(int(a)) for a in m.ethical_areas]
            groups["ethics_areas"] = {}
            for name, case in CASES.items():
                index = getattr(m.ethical.expose, name).area_delta_mpi
                groups["ethics_areas"][name] = {}
                for key, group in _case_groups(case):
                    # areas sending no drivers have no value
                    values = np.where(exposed, group_values(result, index, **group), np.nan)
                    groups["ethics_areas"][name][key] = {
                        "column": index.name,
                        "values": dict(zip(areas, values.astype(float).tolist())),
                    }
            groups["flagged_areas"] = [int(a) for a in m.ethical_areas[flagged]]
            groups["attributed_share"] = float(m.attributed_share)

        return MobilityModelOutput(
            base={k: ev(i[0]) for k, i in indexes.items()},
            modified={k: ev(i[1]) for k, i in indexes.items()},
            base_zone={k: ev(i[2]) for k, i in indexes.items()},
            modified_zone={k: ev(i[3]) for k, i in indexes.items()},
            kpis={k: _plain(v) for k, v in compute_kpis(m, result).items()},
            ethics=ethics,
            **groups,
        )
