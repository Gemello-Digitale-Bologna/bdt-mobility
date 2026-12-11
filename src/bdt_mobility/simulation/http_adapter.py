"""HTTP adapter: the dashboard drives the model through the REST API.

This process never builds the model: it imports neither
``bdt_mobility.model`` nor ``civic_digital_twins`` — only ``httpx``, numpy,
geopandas and plain JSON — so it exercises the same client/server boundary a
production frontend uses.
"""

from __future__ import annotations

import functools
from typing import Any

import geopandas as gpd
import httpx
import numpy as np

from bdt_mobility.simulation.adapter import AdapterError, DashboardSchema, MobilityAdapter
from bdt_mobility.simulation.backend.errors import InvalidParameters
from bdt_mobility.simulation.backend.output import EthicsMap, MetricSeries, MobilityOutput

__all__ = ["HttpAdapter", "output_from_json"]


def _array(values: Any) -> np.ndarray:
    # JSON null (non-finite value) becomes NaN
    return np.array(values, dtype=float)


def output_from_json(data: dict[str, Any]) -> MobilityOutput:
    """Build a :class:`MobilityOutput` from a ``/evaluate`` JSON response."""
    ethics = data.get("ethics")
    return MobilityOutput(
        series={
            metric: MetricSeries(
                base=_array(s["base"]),
                modified=_array(s["modified"]),
                base_zone=_array(s["base_zone"]),
                modified_zone=_array(s["modified_zone"]),
            )
            for metric, s in data["series"].items()
        },
        kpis=data["kpis"],
        ethics=None if ethics is None else {
            case: {
                gender: EthicsMap(
                    column=e["column"],
                    values={int(z): (np.nan if v is None else float(v))
                            for z, v in e["values"].items()},
                )
                for gender, e in maps.items()
            }
            for case, maps in ethics.items()
        },
    )


class HttpAdapter(MobilityAdapter):
    """`MobilityAdapter` backed by the REST API (``bdt_mobility.simulation.api``).

    Parameters
    ----------
    base_url :
        Base URL of the API, e.g. ``http://localhost:8001``.
    model_key :
        Model key in the API's registry.
    timeout :
        Per-request timeout in seconds (an evaluation takes a few seconds).
    client :
        Pre-built HTTP client (tests); *base_url* and *timeout* are then ignored.
    """

    def __init__(self, base_url: str = "", model_key: str = "bologna", *,
                 timeout: float = 120.0, client: httpx.Client | None = None) -> None:
        self._model_key = model_key
        self._client = client if client is not None else httpx.Client(base_url=base_url,
                                                                      timeout=timeout)

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def __enter__(self) -> HttpAdapter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            resp = self._client.request(method, f"/models/{self._model_key}/{path}", **kwargs)
        except httpx.HTTPError as e:
            raise AdapterError(f"Model API unreachable: {e}") from e
        if resp.status_code == 422:
            raise InvalidParameters(resp.json().get("detail"))
        if resp.is_error:
            raise AdapterError(f"Model API error: HTTP {resp.status_code}")
        return resp.json()

    def schema(self, lang: str) -> DashboardSchema:
        """Fetched on every call: the caller decides how long to cache it."""
        return DashboardSchema.from_json(self._request("GET", "schema", params={"lang": lang}))

    @functools.cached_property
    def _zones(self) -> gpd.GeoDataFrame:
        fc = self._request("GET", "zones")
        gdf = gpd.GeoDataFrame.from_features(fc["features"], crs="EPSG:4326")
        gdf["index"] = gdf["index"].astype(int)
        gdf["id_zone"] = gdf["id_zone"].astype(int)
        gdf = gdf.sort_values("index").reset_index(drop=True)
        return gdf[["index", "id_zone", "name", "geometry"]]

    def zones(self) -> gpd.GeoDataFrame:
        return self._zones

    def run(self, param_overrides: dict[str, Any]) -> MobilityOutput:
        data = self._request("POST", "evaluate", json={"param_overrides": param_overrides})
        return output_from_json(data)
