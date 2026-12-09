"""Parameter schema of the mobility model and validation of overrides.

The schema is the single, ordered list of the parameters a frontend can tune,
keyed by ``Index.name`` — the convention of ``civic_digital_twins``
(``ModelEvaluator.input_schema``, ``build_scenario``). These names are a
public contract (API, saved parameter sets): ``tests/simulation/backend``
pins them. Presentation fields (group, label, slider range) live on
:class:`MobilityParameterMeta`, which extends the library's
:class:`~civic_digital_twins.dt_model.ParameterMeta`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from civic_digital_twins.dt_model import DistributionIndex, Index, ParameterMeta

from bdt_mobility.modules.ethics.model import CASES, PerceivedIndicator
from bdt_mobility.simulation.backend.errors import InvalidParameters
from bdt_mobility.simulation.i18n import translate

__all__ = [
    "MobilityParameterMeta",
    "build_parameter_schema",
    "parameter_indexes",
    "validate_overrides",
    "vector_slots",
]

DAY_SECONDS = 24 * 3600


@dataclass
class MobilityParameterMeta(ParameterMeta):
    """`ParameterMeta` with the presentation fields of the dashboard sliders.

    ``unit == "time"`` marks a time of day, in seconds since midnight (shown
    as ``HH:mm``). ``default_range`` is the ``(lo, hi)`` default of a
    ``distribution`` parameter. Values outside ``[min_value, max_value]`` are
    rejected by :func:`validate_overrides`.
    """

    group: str = ""
    label: str = ""
    unit: str = ""
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None
    default_range: tuple[float, float] | None = None


def _scalar(index: Index, *, group: str, label: str, min_value: float,
            max_value: float, step: float, unit: str = "") -> tuple[MobilityParameterMeta, Index]:
    return MobilityParameterMeta(
        name=index.name,
        kind="scalar",
        support=[],
        default=float(index.concrete_default),
        group=group,
        label=label,
        unit=unit,
        min_value=min_value,
        max_value=max_value,
        step=step,
    ), index


def _uniform(index: DistributionIndex, *, group: str, label: str, min_value: float,
             max_value: float, step: float) -> tuple[MobilityParameterMeta, Index]:
    loc, scale = float(index.params["loc"]), float(index.params["scale"])
    return MobilityParameterMeta(
        name=index.name,
        kind="distribution",
        distribution_family="uniform",
        support=[],
        group=group,
        label=label,
        min_value=min_value,
        max_value=max_value,
        step=step,
        default_range=(loc, loc + scale),
    ), index


def build_parameter_schema(model, config_params: Mapping[str, Any],
                           lang: str = "it") -> list[MobilityParameterMeta]:
    """Return the ordered parameter schema of *model*, labels in *lang*.

    *model* is a :class:`~bdt_mobility.model.MobilityModel` (or anything with
    the same ``I_P_*`` / ``I_B_*`` attributes). Which behavioural parameters
    are tunable depends on ``time_shift_strategy`` and ``modal_shift_option``
    in *config_params*.
    """
    return [spec for spec, _ in _parameters(model, config_params, lang)]


def parameter_indexes(model, config_params: Mapping[str, Any]) -> dict[str, Index]:
    """Return ``{index name: model Index}`` for the parameters of the schema.

    The ``index_map`` of ``civic_digital_twins.dt_model.build_scenario``.
    """
    return {spec.name: index for spec, index in _parameters(model, config_params)}


def vector_slots(model, config_params: Mapping[str, Any]) -> dict[str, tuple[Index, int]]:
    """``{parameter name: (vector index, position)}`` of the parameters that set one
    element of a vector input: the ticket cost per euro class and, with ethics, the
    sensibility of each perceived indicator of a case.
    """
    slots = {cost.name: (model._I_P_cost_vector, e) for e, cost in enumerate(model.I_P_cost)}
    if config_params.get("enable_ethics"):
        slots |= {_sensibility_name(case, i): (_sensibility_weights(model, case),
                                               case.labels.index(i.name))
                  for case, i in _perceived()}
    return slots


def _perceived():
    return [(case, i) for case in CASES.values() for i in case.indicators
            if isinstance(i, PerceivedIndicator)]


def _sensibility_name(case, indicator) -> str:
    return f"sensibility {case.name} {indicator.name}"


def _sensibility_weights(model, case) -> Index:
    return getattr(model.inputs, f"i_e_sensibility_weights_{case.name}")


def _parameters(model, config_params: Mapping[str, Any],
                lang: str = "it") -> list[tuple[MobilityParameterMeta, Index]]:
    """The schema entries with their model index — single source of both."""
    def tr(key: str) -> str:
        return translate(key, lang)

    m = model
    g = tr("params_policy")
    entries = [
        _scalar(m.I_P_start_time, group=g, label=tr("params_start_time"), unit="time",
                min_value=0.0, max_value=DAY_SECONDS - 900.0, step=900.0),
        _scalar(m.I_P_end_time, group=g, label=tr("params_end_time"), unit="time",
                min_value=0.0, max_value=DAY_SECONDS - 900.0, step=900.0),
        _scalar(m.I_P_fraction_exempted, group=g, label=tr("params_exempted"),
                min_value=0.0, max_value=1.0, step=0.05),
    ]

    g = tr("params_ticket")
    entries += [
        _scalar(cost, group=g, label=tr("params_ticket_cost").format(e),
                min_value=0.0, max_value=10.0, step=0.25)
        for e, cost in enumerate(m.I_P_cost)
    ]

    g = tr("params_behavior")
    entries += [
        _uniform(m.I_B_p50_cost, group=g, label=tr("params_acceptable_cost"),
                 min_value=0.0, max_value=15.0, step=0.25),
        _scalar(m.I_B_p50_anticipating, group=g, label=tr("params_propensity_forward"),
                min_value=0.0, max_value=6.0, step=0.10),
        _scalar(m.I_B_p50_postponing, group=g, label=tr("params_propensity_postpone"),
                min_value=0.0, max_value=6.0, step=0.10),
    ]
    if config_params["time_shift_strategy"] != "fixed":
        entries += [
            _scalar(m.I_B_p50_anticipation, group=g, label=tr("params_median_forward"),
                    min_value=0.10, max_value=6.0, step=0.10),
            _scalar(m.I_B_p50_postponement, group=g, label=tr("params_median_postpone"),
                    min_value=0.10, max_value=6.0, step=0.10),
        ]

    g = tr("params_tpm")
    entries += [
        _scalar(m.I_P_pt_frequency_modification, group=g, label=tr("params_pt_frequency"),
                min_value=-1.0, max_value=1.0, step=0.25),
        _scalar(m.I_P_pt_capillarity_modification, group=g, label=tr("params_pt_capillarity"),
                min_value=-1.0, max_value=1.0, step=0.25),
        _scalar(m.I_P_pt_cost_modification, group=g, label=tr("params_pt_cost"),
                min_value=-1.0, max_value=1.0, step=0.25),
        _scalar(m.I_P_pt_time_modification, group=g, label=tr("params_pt_time"),
                min_value=-1.0, max_value=1.0, step=0.25),
    ]

    if config_params["modal_shift_option"] not in ("no", "active"):
        g = tr("params_tpm_behavior")
        entries += [
            _scalar(m.I_B_pt_capillarity, group=g, label=tr("params_behavior_capillarity"),
                    min_value=0.0, max_value=10.0, step=0.5),
            _scalar(m.I_B_pt_frequency, group=g, label=tr("params_behavior_frequency"),
                    min_value=-3.0, max_value=0.0, step=0.05),
            _scalar(m.I_B_pt_cost, group=g, label=tr("params_behavior_cost"),
                    min_value=-1.0, max_value=0.0, step=0.05),
            _scalar(m.I_B_pt_time, group=g, label=tr("params_behavior_time"),
                    min_value=0.0, max_value=0.1, step=0.01),
        ]

    if config_params.get("enable_ethics"):
        g = tr("params_ethics")
        entries.append(_scalar(m.inputs.i_e_k_scale, group=g, label=tr("params_k_scale"),
                               min_value=0.0, max_value=3.0, step=0.1))
        # one scalar view per element of the sensibility weights, like the ticket costs
        entries += [
            _scalar(Index(_sensibility_name(case, i), i.sensibility), group=g,
                    label=tr("params_sensibility").format(
                        case=tr(f"ethical_case_{case.name}"),
                        indicator=tr(f"ethical_indicator_{i.name}")),
                    min_value=0.0, max_value=1.0, step=0.05)
            for case, i in _perceived()
        ]
    return entries


def _number(name: str, value: Any, spec: MobilityParameterMeta) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidParameters(f"{name!r}: expected a number, got {value!r}")
    value = float(value)
    if not math.isfinite(value):
        raise InvalidParameters(f"{name!r}: expected a finite number, got {value!r}")
    if ((spec.min_value is not None and value < spec.min_value)
            or (spec.max_value is not None and value > spec.max_value)):
        raise InvalidParameters(
            f"{name!r}: {value!r} outside [{spec.min_value}, {spec.max_value}]")
    return value


def validate_overrides(param_overrides: Mapping[str, Any],
                       spec_map: Mapping[str, MobilityParameterMeta]) -> None:
    """Check ``{index name: value}`` overrides before ``build_scenario``.

    ``build_scenario`` silently ignores unknown names and does not check values:
    this function rejects them. Scalars are numbers; distributions are
    ``[lo, hi]`` pairs with ``lo <= hi``; every number must lie in the
    ``[min_value, max_value]`` of its parameter. No check across parameters: an
    end time before the start time is accepted.

    Raises
    ------
    InvalidParameters
        On an unknown parameter name or a malformed or out-of-range value.
    """
    unknown = sorted(set(param_overrides) - set(spec_map))
    if unknown:
        raise InvalidParameters(f"Unknown parameters: {unknown}")
    for name, value in param_overrides.items():
        spec = spec_map[name]
        if spec.kind == "distribution":
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                raise InvalidParameters(f"{name!r}: expected a [lo, hi] pair, got {value!r}")
            lo, hi = _number(name, value[0], spec), _number(name, value[1], spec)
            if hi < lo:
                raise InvalidParameters(f"{name!r}: lo must not exceed hi, got {value!r}")
        else:
            _number(name, value, spec)
