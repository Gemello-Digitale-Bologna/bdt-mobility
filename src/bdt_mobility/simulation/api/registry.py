"""Model-key -> backend wiring for the REST API.

One entry per city: today only ``bologna``. Backends are expensive to build
(model construction, zone shapes), so each is built once per process — at
startup by :func:`warm_up` (FastAPI lifespan), or lazily on first use.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any


def _mobility_backend() -> Any:
    from bdt_mobility.simulation.backend import MobilityBackend

    return MobilityBackend()


#: model key -> factory of its backend
BACKEND_REGISTRY: dict[str, Callable[[], Any]] = {
    "bologna": _mobility_backend,
}

MODEL_TITLES: dict[str, str] = {
    "bologna": "Bologna",
}

if BACKEND_REGISTRY.keys() != MODEL_TITLES.keys():  # configuration error: fail at import
    raise RuntimeError("BACKEND_REGISTRY and MODEL_TITLES must have the same model keys")

_backends: dict[str, Any] = {}
_lock = threading.Lock()


def get_backend(model_key: str) -> Any:
    """Return the (process-wide, lazily built) backend of *model_key*.

    Raises
    ------
    KeyError
        If *model_key* is not in :data:`BACKEND_REGISTRY`.
    """
    factory = BACKEND_REGISTRY[model_key]
    with _lock:
        if model_key not in _backends:
            _backends[model_key] = factory()
        return _backends[model_key]


def warm_up() -> None:
    """Build every registered backend; any failure (e.g. missing data) propagates."""
    for model_key in BACKEND_REGISTRY:
        get_backend(model_key)


def is_ready() -> bool:
    """True when every registered backend is built."""
    return bool(BACKEND_REGISTRY) and all(key in _backends for key in BACKEND_REGISTRY)


def reset() -> None:
    """Drop the built backends (tests)."""
    with _lock:
        _backends.clear()
