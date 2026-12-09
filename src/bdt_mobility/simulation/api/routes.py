"""REST routes over the computation backends, one generic set keyed by ``{model_key}``."""

from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query

from bdt_mobility.simulation.api import registry
from bdt_mobility.simulation.api.schemas import (
    EvaluateRequest,
    EvaluateResponse,
    ModelInfo,
    ModelSchema,
)
from bdt_mobility.simulation.backend.errors import InvalidParameters

router = APIRouter(prefix="/models", tags=["models"])

Lang = Literal["it", "en"]


def _get_backend_or_404(model_key: str) -> Any:
    try:
        return registry.get_backend(model_key)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown model: {model_key!r}") from None


@router.get("", response_model=list[ModelInfo])
def list_models() -> list[ModelInfo]:
    """List the available models."""
    return [
        ModelInfo(key=key, title=registry.MODEL_TITLES[key])
        for key in registry.BACKEND_REGISTRY
    ]


@router.get("/{model_key}/schema", response_model=ModelSchema)
def get_schema(model_key: str, lang: Lang = Query("it")) -> ModelSchema:
    """Ordered parameter schema and presentation metadata, labels in *lang*."""
    backend = _get_backend_or_404(model_key)
    return ModelSchema.model_validate(backend.schema(lang), from_attributes=True)


@router.get("/{model_key}/zones", response_model=dict[str, Any])
def get_zones(model_key: str) -> dict[str, Any]:
    """Zones inside the zone of interest, as a GeoJSON FeatureCollection (lat/long).

    Feature properties: ``index`` (row of the per-zone series), ``id_zone``, ``name``.
    """
    backend = _get_backend_or_404(model_key)
    return json.loads(backend.zones().to_json(drop_id=True))


@router.get("/{model_key}/areas", response_model=dict[str, Any])
def get_areas(model_key: str) -> dict[str, Any]:
    """Statistical areas of the ethical model, as a GeoJSON FeatureCollection (lat/long); empty
    without ethics.

    Feature properties: ``index`` (key of the areas in ``ethics_data``), ``code``, ``name``.
    """
    backend = _get_backend_or_404(model_key)
    return json.loads(backend.areas().to_json(drop_id=True))


@router.post("/{model_key}/evaluate", response_model=EvaluateResponse)
def evaluate(model_key: str, body: EvaluateRequest) -> EvaluateResponse:
    """Evaluate the model under the given parameter overrides.

    Invalid overrides give ``422``; a failure inside the model gives ``500``
    (logged by the server, details not returned).
    """
    backend = _get_backend_or_404(model_key)
    try:
        output = backend.evaluate(body.param_overrides)
    except InvalidParameters as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return EvaluateResponse.from_output(output)
