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
    Index,
    ModelEvaluator,
    ModelOutput,
    Scenario,
    build_scenario,
)

from bdt_mobility.model import MOBILITY_FUNCTIONS, MobilityModel, compute_kpis
from bdt_mobility.model.axis import POPULATION
from bdt_mobility.modules.ethics.model import CASES, delta_mpi_map, group_values
from bdt_mobility.simulation.backend.output import (
    METRICS,
    EthicsData,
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
    vector_slots,
)

__all__ = ["MobilityEvaluator", "MobilityModelOutput"]


def _plain(value: Any) -> Any:
    """numpy scalar -> Python scalar (JSON-serialisable)."""
    return value.item() if isinstance(value, np.generic) else value


#: Measures of :class:`~.output.EthicsData` -> the ethical model output, by area and by zone.
AREA_MEASURES = {"baseline": "baseline_mpi", "modified": "modified_mpi",
                 "baseline_level": "baseline_levels", "modified_level": "modified_levels",
                 "residents": "residents"}
ZONE_MEASURES = {"baseline": "zone_baseline_mpi", "modified": "zone_modified_mpi",
                 "baseline_level": "zone_baseline_levels",
                 "modified_level": "zone_modified_levels", "residents": "zone_residents"}


def _ethics_map(index, values: Mapping) -> dict[str, Any]:
    return {"column": index.name, "values": {str(int(k)): float(v) for k, v in values.items()}}


def _ethics_maps(maps: Mapping[str, Mapping[str, Any]]) -> dict[str, EthicsMap]:
    return {
        key: EthicsMap(column=m["column"],
                       values={int(k): float(v) for k, v in m["values"].items()})
        for key, m in maps.items()
    }


@dataclass(eq=False)
class MobilityModelOutput(ModelOutput):
    """Output of one evaluation, as a CDT :class:`ModelOutput`.

    Flat fields, so that the library's default ``to_dict`` / ``from_dict``
    apply: ``base``, ``modified`` (totals, ``(T,)``), ``base_zone``,
    ``modified_zone`` (per zone, ``(Z, T)``) are keyed by metric; ``ethics``
    is ``{case: {group: {"column": str, "values": {zone: value}}}}`` (zone
    keys as strings, NaN = no value) or ``None``; ``ethics_data`` is
    ``{case: {"thresholds": [...], "areas"|"zones": {group: {measure: map}}}}``
    with maps as in ``ethics`` (see :class:`~.output.EthicsData`) or ``None``.
    """

    base: dict[str, np.ndarray]
    modified: dict[str, np.ndarray]
    base_zone: dict[str, np.ndarray]
    modified_zone: dict[str, np.ndarray]
    kpis: dict[str, Any]
    ethics: dict[str, dict[str, dict[str, Any]]] | None = None
    ethics_data: dict[str, dict[str, Any]] | None = None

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
            ethics=None if self.ethics is None else {
                case: _ethics_maps(maps) for case, maps in self.ethics.items()
            },
            ethics_data=None if self.ethics_data is None else {
                case: EthicsData(
                    thresholds=list(d["thresholds"]),
                    areas={g: _ethics_maps(maps) for g, maps in d["areas"].items()},
                    zones={g: _ethics_maps(maps) for g, maps in d["zones"].items()},
                )
                for case, d in self.ethics_data.items()
            },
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
        self._slots = vector_slots(model, self._config_params)

    @property
    def ethics_enabled(self) -> bool:
        return bool(self._config_params.get("enable_ethics"))

    def input_schema(self) -> dict[str, MobilityParameterMeta]:
        """``{index name: parameter metadata}`` of the tunable parameters (labels in Italian)."""
        return dict(self._spec_map)

    @property
    def eval_functions(self):
        return MOBILITY_FUNCTIONS

    def make_scenario(self, param_overrides: Mapping[str, Any] | None = None) -> Scenario:
        """Build the :class:`Scenario` of name-keyed overrides (see :meth:`input_schema`).

        Overrides are validated first (``build_scenario`` would silently drop
        unknown names). The parameters of :func:`vector_slots` (the ticket cost
        per euro class, the ethical sensibilities) are not indexes of the model,
        only views of one element of a vector input: they are folded into one
        override of each vector instead of going through ``build_scenario``.

        Raises
        ------
        InvalidParameters
            On an unknown parameter name or a malformed or out-of-range value.
        """
        param_overrides = dict(param_overrides or {})
        validate_overrides(param_overrides, self._spec_map)
        vectors: dict[Index, np.ndarray] = {}
        for name in [n for n in param_overrides if n in self._slots]:
            vector, position = self._slots[name]
            values = vectors.setdefault(vector, np.array(vector.concrete_default, dtype=float))
            values[position] = float(param_overrides.pop(name))
        scenario = build_scenario(self._model, param_overrides, self._index_map, self._spec_map)
        if not vectors:
            return scenario
        return Scenario(self._model, overrides={**scenario.overrides, **vectors})

    def post_process(self, scenario: Scenario, result: EvaluationResult) -> MobilityModelOutput:
        """Expected values of the series, the KPIs and (if enabled) the ethics maps."""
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

        ethics = ethics_data = None
        if self.ethics_enabled:
            ethics, ethics_data = {}, {}
            out = m.ethical.outputs
            for name, case in CASES.items():
                covered = out.covered[name]

                def zone_map(index, group):
                    return _ethics_map(index, delta_mpi_map(result, index, covered, m.in_zones,
                                                            **group))

                def area_map(index, group):
                    return _ethics_map(index, dict(enumerate(group_values(result, index, **group))))

                # The groups of the axes the case carries, the total on the others.
                axes = [list(e) if a in case.axes else [e.TOTAL] for a, e in POPULATION.items()]
                ethics[name], areas, zones = {}, {}, {}
                for groups in product(*axes):
                    group = {a.name: g for a, g in zip(POPULATION, groups)}
                    key = ethics_group(*(g.name.lower() for g in groups))
                    ethics[name][key] = zone_map(out.delta_mpi[name], group)
                    areas[key] = {measure: area_map(getattr(out, field)[name], group)
                                  for measure, field in AREA_MEASURES.items()}
                    zones[key] = {measure: zone_map(getattr(out, field)[name], group)
                                  for measure, field in ZONE_MEASURES.items()}
                ethics_data[name] = {
                    "thresholds": ev(out.fragility_thresholds[name]).tolist(),
                    "areas": areas,
                    "zones": zones,
                }

        return MobilityModelOutput(
            base={k: ev(i[0]) for k, i in indexes.items()},
            modified={k: ev(i[1]) for k, i in indexes.items()},
            base_zone={k: ev(i[2]) for k, i in indexes.items()},
            modified_zone={k: ev(i[3]) for k, i in indexes.items()},
            kpis={k: _plain(v) for k, v in compute_kpis(m, result).items()},
            ethics=ethics,
            ethics_data=ethics_data,
        )
