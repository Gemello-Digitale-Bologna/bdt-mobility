"""A value without and with the policy: the shape of most indicators."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

__all__ = ["BeforeAfter"]


@dataclass(frozen=True)
class BeforeAfter:
    """A value ``before`` (without the policy) and ``after`` (with it): numbers, or arrays of
    the same shape (e.g. one value per statistical area)."""

    before: Any
    after: Any

    @property
    def delta(self):
        """``after - before``."""
        return self.after - self.before

    @property
    def percent(self):
        """The change in percent of ``before``; 0 where ``before`` is 0."""
        before = np.asarray(self.before, dtype=float)
        percent = np.divide(100 * (np.asarray(self.after, dtype=float) - before), before,
                            out=np.zeros_like(before), where=before != 0)
        return float(percent) if percent.ndim == 0 else percent
