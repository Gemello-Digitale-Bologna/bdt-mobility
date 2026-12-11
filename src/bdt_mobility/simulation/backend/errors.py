"""Errors of the computation backend (no dependencies: the HTTP dashboard imports this)."""

from __future__ import annotations

__all__ = ["InvalidParameters"]


class InvalidParameters(ValueError):
    """Parameter overrides rejected by the backend: unknown id, malformed or out-of-range value.

    A client error (HTTP 422), as opposed to a failure inside the model.
    """
