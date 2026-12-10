"""Emissions indicators of the dashboard, from the emissions series of the output: the peak of
the day and the zones where the emissions drop. Plain numpy on the output, without the model."""

from __future__ import annotations

import numpy as np

__all__ = ["peak", "zone_drops"]


def peak(emissions) -> dict:
    """The highest emissions of a time step without and with the policy (``before``, ``after``)
    and their time steps."""
    return dict(before=float(emissions.base.max()), after=float(emissions.modified.max()),
                before_step=int(emissions.base.argmax()),
                after_step=int(emissions.modified.argmax()))


def zone_drops(emissions) -> dict:
    """The zones whose emissions of the day drop with the policy: how many (``down``) of all the
    ``zones``, and the ``largest`` drop, ``(row, percent)`` (the row of the per-zone series), or
    ``None`` if none drops."""
    before, after = emissions.base_zone.sum(axis=1), emissions.modified_zone.sum(axis=1)
    percent = np.divide(100 * (after - before), before, out=np.zeros_like(before),
                        where=before > 0)
    down = percent < 0
    row = int(percent.argmin())
    return dict(down=int(down.sum()), zones=len(percent),
                largest=(row, float(percent[row])) if down.any() else None)
