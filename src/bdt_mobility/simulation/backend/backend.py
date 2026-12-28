"""`MobilityBackend` — frontend-agnostic entry point to the mobility model.

Builds the model and its :class:`~.evaluator.MobilityEvaluator` once, exposes the
parameter schema (with presentation fields) and the zones, and evaluates overrides
keyed by ``Index.name`` into a plain :class:`MobilityOutput`. No Streamlit, FastAPI
or other UI/transport code: the dashboard (in-process) and the REST API both sit on
top of this class.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Mapping
from typing import Any

import geopandas as gpd
import pandas as pd
from civic_digital_twins.dt_model import EvaluationConfig

from bdt_mobility.model import (
    ENSEMBLE_SIZE,
    ETHICAL_YEAR,
    MobilityModel,
    behavioral_params,
    policy_params,
)
from bdt_mobility.model import (
    config_params as default_config_params,
)
from bdt_mobility.model.axis import POPULATION
from bdt_mobility.modules.ethics.model import CASES
from bdt_mobility.simulation.backend.errors import InvalidParameters
from bdt_mobility.simulation.backend.evaluator import MobilityEvaluator
from bdt_mobility.simulation.backend.output import MobilityOutput
from bdt_mobility.simulation.backend.parameters import (
    MobilityParameterMeta,
    build_parameter_schema,
)
from bdt_mobility.simulation.backend.presentation import kpi_groups
from bdt_mobility.utils import constants, data_reader, paths

__all__ = ["DEFAULT_SEED", "MobilityBackend", "load_areas", "load_zones"]

logger = logging.getLogger(__name__)

#: Seed of the evaluation ensemble: same parameters, same result.
DEFAULT_SEED = 89


def load_zones() -> gpd.GeoDataFrame:
    """Return the OD zones inside the zone of interest, in lat/long.

    Columns ``index`` (position on the model's zone axis), ``id_zone``,
    ``name`` and ``geometry``; rows sorted by ``index``.
    """
    gdf_zoi = data_reader.ZOI_shape(paths.PathRegistry.ZOI_BORDER)
    inside, outside = data_reader.AOI_shapes(
        paths.PathRegistry.OD_SHAPE_ZONE, aoi_type="od", df_around=gdf_zoi, return_type="both"
    )
    inside["type_zoi"] = "inside"
    outside["type_zoi"] = "outside"
    zones = pd.concat(
        [inside.to_crs(constants.CRS_LATLONG), outside.to_crs(constants.CRS_LATLONG)], axis=0
    )
    zones["id_zone"] = zones["id_zone"].astype(int)
    zones = zones.reset_index(drop=True).reset_index().sort_values(by="index")
    zones = zones[zones["type_zoi"] == "inside"]
    return gpd.GeoDataFrame(
        zones[["index", "id_zone", "name", "geometry"]], geometry="geometry",
        crs=constants.CRS_LATLONG,
    ).reset_index(drop=True)


def load_areas() -> gpd.GeoDataFrame:
    """Statistical areas in lat/long: ``code``, ``name``, ``geometry``."""
    areas = gpd.read_parquet(paths.PathRegistry.FRAGILITIES_STATISTICAL_AREAS)
    areas = areas.set_geometry("geo_shape")
    areas = areas.rename(columns={"codice_area_statistica": "code", "area_statistica": "name"})
    areas = areas.rename_geometry("geometry").to_crs(constants.CRS_LATLONG)
    return areas[["code", "name", "geometry"]].sort_values("code").reset_index(drop=True)


class MobilityBackend:
    """Computation backend of the mobility model.

    Parameters
    ----------
    config_params :
        Model configuration (``decision_strategy``, ``enable_ethics``, ...);
        defaults to ``bdt_mobility.model.config_params``. With ``fragility_groups`` the
        groups are a choice of each evaluation (see :meth:`evaluate`): a second model,
        without them, is built too.
    ensemble_size, seed :
        Size and seed of the evaluation ensemble (an ``EvaluationConfig``) —
        compute-quality settings, owned here rather than by any frontend.
    """

    def __init__(self, config_params: Mapping[str, Any] | None = None, *,
                 ensemble_size: int = ENSEMBLE_SIZE, seed: int | None = DEFAULT_SEED) -> None:
        self._config_params = dict(
            default_config_params if config_params is None else config_params
        )
        self._eval_config = EvaluationConfig(ensemble_size=ensemble_size, ensemble_seed=seed)

        self._model, self._evaluator = self._build(self._config_params)
        # Same model without the fragility groups; None when they are not enabled.
        self._plain_evaluator = None
        if self._evaluator.groups_enabled:
            _, self._plain_evaluator = self._build(
                {**self._config_params, "fragility_groups": False}
            )
        self._zones = load_zones()

    @staticmethod
    def _build(config_params: Mapping[str, Any]) -> tuple[MobilityModel, MobilityEvaluator]:
        config = MobilityModel.default_config(config_params=config_params)
        inputs = MobilityModel.default_inputs(
            config=config, policy_params=policy_params, behavioral_params=behavioral_params
        )
        model = MobilityModel(config=config, inputs=inputs)
        return model, MobilityEvaluator(model, config_params)

    @property
    def model(self) -> MobilityModel:
        """The live model instance."""
        return self._model

    @property
    def evaluator(self) -> MobilityEvaluator:
        """The CDT evaluator: ``evaluate``, ``start``/``resume``, ``get_index_diffs``, ..."""
        return self._evaluator

    @property
    def eval_config(self) -> EvaluationConfig:
        """Ensemble size and seed of :meth:`evaluate`."""
        return self._eval_config

    @property
    def ethics_enabled(self) -> bool:
        return self._evaluator.ethics_enabled

    def parameter_schema(self, lang: str = "it") -> list[MobilityParameterMeta]:
        """Ordered, self-describing parameter schema, labels in *lang*."""
        return build_parameter_schema(self._model, self._config_params, lang)

    def schema(self, lang: str = "it") -> dict[str, Any]:
        """Parameter schema plus the presentation metadata a frontend needs."""
        return {
            "metadata": {
                "kpi_groups": kpi_groups(lang),
                "ethics_enabled": self.ethics_enabled,
                "fragility_groups": self._evaluator.groups_enabled,
                "ethical_year": ETHICAL_YEAR,
                # case -> the population axes it carries; axis -> its groups
                "ethical_cases": {name: [a.name for a in case.axes] for name, case in CASES.items()},
                "ethical_axes": {a.name: [g.name.lower() for g in e] for a, e in POPULATION.items()},
                "ensemble_size": self._eval_config.ensemble_size,
            },
            "indexes": self.parameter_schema(lang),
        }

    def zones(self) -> gpd.GeoDataFrame:
        """Zones inside the zone of interest (see :func:`load_zones`)."""
        return self._zones.copy()

    @functools.cached_property
    def _areas(self) -> gpd.GeoDataFrame:
        return load_areas()

    def areas(self) -> gpd.GeoDataFrame:
        """Statistical areas (see :func:`load_areas`), read on first use."""
        return self._areas.copy()

    def evaluate(self, param_overrides: Mapping[str, Any] | None = None, *,
                 fragility_groups: bool | None = None) -> MobilityOutput:
        """Evaluate the model under ``{index name: value}`` overrides.

        Absent parameters keep their default. See
        :func:`~bdt_mobility.simulation.backend.parameters.validate_overrides` for
        the value formats. ``fragility_groups`` picks the model with or without the
        fragility groups (``None``: as configured); ``False`` gives the output of a
        backend configured without them.

        Raises
        ------
        InvalidParameters
            On unknown parameters or malformed or out-of-range values, or on
            ``fragility_groups`` when the configuration does not enable them. Any other
            exception is a failure of the model, not of the input.
        """
        evaluator = self._evaluator_for(fragility_groups)
        scenario = evaluator.make_scenario(param_overrides)
        return evaluator.evaluate(scenario, self._eval_config).to_output()

    def _evaluator_for(self, fragility_groups: bool | None) -> MobilityEvaluator:
        if fragility_groups is None or fragility_groups == self._evaluator.groups_enabled:
            return self._evaluator
        if self._plain_evaluator is None:
            raise InvalidParameters("'fragility_groups' is not enabled for this model")
        return self._plain_evaluator
