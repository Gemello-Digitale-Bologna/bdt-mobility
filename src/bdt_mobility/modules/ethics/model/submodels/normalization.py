"""Normalization sub-model — [H.1] NormalizationModel."""

from __future__ import annotations

import numpy as np
import pandas as pd
from civic_digital_twins.dt_model import ConstIndex, Index, Model, config, define, inputs, outputs

from bdt_mobility.model.axis import POPULATION_AXES, POPULATION_SHAPE

from ..utils.indicators import Case, Indicator, StructuralIndicator
from ..utils.normalization import Normalization, Scale, as_is

# ---------------------------------------------------------------------------
# [H.1] NormalizationModel
# ---------------------------------------------------------------------------


@define("Normalization")
class NormalizationModel(Model):
    """``normalized_indicators = base + points · (indicators ** exponent − center)``.

    The :class:`Scale` of each indicator from ``technique`` on the case's history (structural) or
    as is (perceived), per group; ``points = ± 100 / span``, ``-`` for inverse indicators;
    ``exponent`` -1 for reciprocal scales, 1 otherwise.

    Parameters
    ----------
    indicators :
        Indicators per area, indicator and group.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`NormalizationModel`."""

        indicators: Index

    @outputs
    class Outputs:
        """Outputs of :class:`NormalizationModel`."""

        normalized_indicators: Index

    @config
    class Config:
        case: Case
        # Indicator columns of the case over every year (from :func:`data_loader.load_indicators`).
        data: pd.DataFrame
        # Simulated year.
        year: str
        technique: Normalization

    def compute(self, inputs: Inputs, config: Config) -> Outputs:
        case = config.case
        scales = [
            (config.technique if isinstance(i, StructuralIndicator) else as_is)(
                config.data, i, config.year
            )
            for i in case.indicators
        ]

        def over_indicators(name: str, values) -> ConstIndex:
            values = np.array([np.broadcast_to(v, POPULATION_SHAPE) for v in values], dtype=float)
            return ConstIndex(
                f"normalization {name} {case.name}", values, axes=(case.axis, *POPULATION_AXES)
            )

        base = over_indicators("base", [s.base for s in scales])
        center = over_indicators("center", [s.center for s in scales])
        points = over_indicators("points", [_points(s, i) for s, i in zip(scales, case.indicators)])
        exponent = over_indicators("exponent", [-1.0 if s.reciprocal else 1.0 for s in scales])
        return NormalizationModel.Outputs(
            normalized_indicators=Index(
                f"normalized indicators {case.name}",
                base + points * (inputs.indicators**exponent - center),
                axes=inputs.indicators.axes,
            )
        )


def _points(scale: Scale, indicator: Indicator) -> np.ndarray:
    """Normalized points per unit of indicator, per group: 100 per span, 0 where the span is 0,
    negative for inverse indicators unless the scale is reciprocal."""
    span = np.broadcast_to(np.asarray(scale.span, dtype=float), POPULATION_SHAPE)
    inverse = getattr(indicator, "inverse", False) and not scale.reciprocal
    sign = -100.0 if inverse else 100.0
    return np.divide(sign, span, out=np.zeros(POPULATION_SHAPE), where=span != 0.0)
