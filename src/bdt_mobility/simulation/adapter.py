"""Adapter interface between the dashboard and the mobility model.

The dashboard never touches the model directly: it talks to a
:class:`MobilityAdapter`, either in-process (:mod:`.local_adapter`, wrapping
``MobilityBackend``) or over HTTP (:mod:`.http_adapter`, talking to the REST
API). Only parameter names, plain values and
:class:`~bdt_mobility.simulation.backend.output.MobilityOutput` cross this boundary.

This module (like :mod:`.http_adapter`) must not import ``bdt_mobility.model``
or ``civic_digital_twins``: the HTTP-driven dashboard runs without them.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import geopandas as gpd

from bdt_mobility.simulation.backend.errors import InvalidParameters
from bdt_mobility.simulation.backend.output import MobilityOutput

__all__ = ["AdapterError", "DashboardSchema", "InvalidParameters", "MobilityAdapter",
           "ParameterSpec"]


class AdapterError(RuntimeError):
    """The model service could not be reached or failed (not an input error)."""


@dataclass
class ParameterSpec:
    """Widget metadata of one tunable parameter (one ``/schema`` ``indexes`` entry).

    ``name`` is the key of the parameter (overrides, widget keys).
    """

    name: str
    kind: str  # "scalar" | "distribution"
    group: str = ""
    label: str = ""
    unit: str = ""  # "time": seconds since midnight
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None
    default: float | None = None
    default_range: tuple[float, float] | None = None

    @property
    def is_time(self) -> bool:
        return self.unit == "time"

    @property
    def is_distribution(self) -> bool:
        return self.kind == "distribution"

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> ParameterSpec:
        """Build from one schema entry; fields this renderer does not use are ignored."""
        default_range = d.get("default_range")
        return cls(
            name=d["name"],
            kind=d["kind"],
            group=d.get("group", ""),
            label=d.get("label", ""),
            unit=d.get("unit", ""),
            min_value=d.get("min_value"),
            max_value=d.get("max_value"),
            step=d.get("step"),
            default=d.get("default"),
            default_range=tuple(default_range) if default_range else None,
        )


@dataclass
class DashboardSchema:
    """Parameter schema plus the presentation metadata of the model."""

    parameters: list[ParameterSpec]
    kpi_groups: list[dict[str, Any]] = field(default_factory=list)
    ethics_enabled: bool = False
    # the model has fragility groups: each evaluation can run with or without them
    fragility_groups: bool = False
    ethical_year: int | None = None
    # case -> the population axes it carries; axis -> its groups, ``total`` first
    ethical_cases: dict[str, list[str]] = field(default_factory=dict)
    ethical_axes: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> DashboardSchema:
        metadata = d.get("metadata", {})
        return cls(
            parameters=[ParameterSpec.from_json(p) for p in d["indexes"]],
            kpi_groups=metadata.get("kpi_groups", []),
            ethics_enabled=bool(metadata.get("ethics_enabled", False)),
            fragility_groups=bool(metadata.get("fragility_groups", False)),
            ethical_year=metadata.get("ethical_year"),
            ethical_cases=metadata.get("ethical_cases", {}),
            ethical_axes=metadata.get("ethical_axes", {}),
        )


class MobilityAdapter(ABC):
    """What the dashboard needs from the model."""

    @abstractmethod
    def schema(self, lang: str) -> DashboardSchema:
        """Parameter schema and presentation metadata, labels in *lang*."""

    @abstractmethod
    def zones(self) -> gpd.GeoDataFrame:
        """Zones inside the zone of interest: ``index``, ``id_zone``, ``name``, ``geometry``.

        Rows sorted by ``index``, the row of each zone in the per-zone series.
        """

    @abstractmethod
    def areas(self) -> gpd.GeoDataFrame:
        """Statistical areas: ``code``, ``name``, ``geometry`` (lat/long)."""

    @abstractmethod
    def run(self, param_overrides: dict[str, Any],
            fragility_groups: bool | None = None) -> MobilityOutput:
        """Evaluate ``{name: value}``: numbers for scalars, ``[lo, hi]`` for distributions.

        ``fragility_groups`` evaluates with or without the fragility groups (``None``: as the
        schema's ``fragility_groups``, which says whether the choice is offered).

        Raises
        ------
        InvalidParameters
            If the overrides are rejected.
        AdapterError
            If the model service cannot be reached or fails (HTTP adapter).
        """
