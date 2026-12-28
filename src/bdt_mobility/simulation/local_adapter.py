"""In-process adapter: the dashboard evaluates the model in its own process."""

from __future__ import annotations

import dataclasses
import functools
from typing import Any

import geopandas as gpd

from bdt_mobility.simulation.adapter import DashboardSchema, MobilityAdapter
from bdt_mobility.simulation.backend import MobilityBackend
from bdt_mobility.simulation.backend.output import MobilityOutput

__all__ = ["LocalAdapter"]


class LocalAdapter(MobilityAdapter):
    """`MobilityAdapter` wrapping a :class:`MobilityBackend` directly (no HTTP)."""

    def __init__(self, backend: MobilityBackend | None = None) -> None:
        self._backend = backend if backend is not None else MobilityBackend()

    def schema(self, lang: str) -> DashboardSchema:
        schema = self._backend.schema(lang)
        # Same path as the HTTP adapter: plain dicts in, renderer specs out.
        return DashboardSchema.from_json({
            "metadata": schema["metadata"],
            "indexes": [dataclasses.asdict(p) for p in schema["indexes"]],
        })

    @functools.cached_property
    def _zones(self) -> gpd.GeoDataFrame:
        return self._backend.zones()

    def zones(self) -> gpd.GeoDataFrame:
        return self._zones

    @functools.cached_property
    def _areas(self) -> gpd.GeoDataFrame:
        return self._backend.areas()

    def areas(self) -> gpd.GeoDataFrame:
        return self._areas

    def run(self, param_overrides: dict[str, Any],
            fragility_groups: bool | None = None) -> MobilityOutput:
        return self._backend.evaluate(param_overrides, fragility_groups=fragility_groups)
