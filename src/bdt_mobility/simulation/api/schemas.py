"""Pydantic request/response models of the REST API.

Array fields travel as plain JSON lists (no base64); non-finite values are
sent as ``null``.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from bdt_mobility.simulation.backend.output import EthicsMap, MetricSeries, MobilityOutput


class ModelInfo(BaseModel):
    """One entry of the ``GET /models`` catalogue."""

    key: str
    title: str


class ParameterSpec(BaseModel):
    """One tunable parameter (mirrors ``MobilityParameterMeta``).

    ``name`` (the model's ``Index.name``) is the key used in ``param_overrides``.
    ``kind`` is ``"scalar"`` (a number) or ``"distribution"`` (a ``[lo, hi]``
    pair, ``default_range`` its default). ``unit == "time"`` marks a time of
    day in seconds since midnight. Values must lie in ``[min_value, max_value]``.
    """

    model_config = ConfigDict(from_attributes=True)

    name: str
    kind: str
    group: str = ""
    label: str = ""
    unit: str = ""
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None
    default: float | None = None
    default_range: tuple[float, float] | None = None
    distribution_family: str | None = None


class KpiGroup(BaseModel):
    label: str
    kpis: dict[str, str]


class SchemaMetadata(BaseModel):
    """Presentation metadata: KPI grouping and display names, ethics settings."""

    kpi_groups: list[KpiGroup]
    ethics_enabled: bool
    fragility_groups: bool = False
    ethical_year: int
    ethical_cases: dict[str, list[str]]
    ethical_axes: dict[str, list[str]]
    ensemble_size: int


class ModelSchema(BaseModel):
    metadata: SchemaMetadata
    indexes: list[ParameterSpec]


class EvaluateRequest(BaseModel):
    """Body of ``POST /models/{model_key}/evaluate``.

    ``param_overrides`` is a partial ``{name: value}`` mapping (names from
    ``/schema``): numbers for scalars, ``[lo, hi]`` with ``lo <= hi`` for
    distributions, all within ``[min_value, max_value]``. Absent parameters
    keep their default. ``fragility_groups`` evaluates with or without the fragility
    groups (absent: with them when the schema's ``fragility_groups`` is set); ``true`` is
    rejected when the schema does not offer them.
    """

    param_overrides: dict[str, Any] = Field(default_factory=dict)
    fragility_groups: bool | None = None


def _json_list(array: np.ndarray) -> list:
    array = np.asarray(array, dtype=float)
    return np.where(np.isfinite(array), array, None).tolist()


def _json_float(value: float) -> float | None:
    value = float(value)
    return value if np.isfinite(value) else None


class MetricSeriesModel(BaseModel):
    """Totals ``(T,)`` and per-zone ``(Z, T)`` expected-value series of a metric."""

    base: list[float | None]
    modified: list[float | None]
    base_zone: list[list[float | None]]
    modified_zone: list[list[float | None]]

    @classmethod
    def from_series(cls, s: MetricSeries) -> MetricSeriesModel:
        return cls(base=_json_list(s.base), modified=_json_list(s.modified),
                   base_zone=_json_list(s.base_zone), modified_zone=_json_list(s.modified_zone))


class EthicsMapModel(BaseModel):
    column: str
    values: dict[int, float | None]

    @classmethod
    def from_map(cls, e: EthicsMap) -> EthicsMapModel:
        return cls(column=e.column, values={z: _json_float(v) for z, v in e.values.items()})


def _ethics_json(maps: dict | None) -> dict | None:
    return None if maps is None else {
        case: {g: EthicsMapModel.from_map(e) for g, e in by_group.items()}
        for case, by_group in maps.items()
    }


class EvaluateResponse(BaseModel):
    """Plain-JSON counterpart of ``MobilityOutput``.

    ``series`` is keyed by metric (``inflow``, ``traffic``, ``emissions``);
    zone rows are in the order of ``GET /models/{model_key}/zones``.
    ``ethics`` is ``{case: {group: map}}`` (group as ``"female/total"``, one group per
    ``ethical_axes`` of the schema), or ``null`` when disabled. The fragility-group fields are
    ``null`` when evaluated without ``fragility_groups``; ``ethics_areas`` is keyed by
    statistical-area code.
    """

    series: dict[str, MetricSeriesModel]
    kpis: dict[str, int | float]
    ethics: dict[str, dict[str, EthicsMapModel]] | None = None
    group_kpis: dict[str, dict[str, dict[str, int | float]]] | None = None
    income_ratio: float | None = None
    ethics_areas: dict[str, dict[str, EthicsMapModel]] | None = None
    flagged_areas: list[int] | None = None
    attributed_share: float | None = None

    @classmethod
    def from_output(cls, output: MobilityOutput) -> EvaluateResponse:
        return cls(
            series={k: MetricSeriesModel.from_series(s) for k, s in output.series.items()},
            kpis=output.kpis,
            ethics=_ethics_json(output.ethics),
            group_kpis=output.group_kpis,
            income_ratio=output.income_ratio,
            ethics_areas=_ethics_json(output.ethics_areas),
            flagged_areas=output.flagged_areas,
            attributed_share=output.attributed_share,
        )
