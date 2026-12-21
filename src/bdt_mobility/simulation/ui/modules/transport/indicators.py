"""Emissions indicators of the dashboard, from the emissions series of the output: the peak of
the day and the zones where the emissions drop. Plain numpy on the output, without the model:
each indicator returns a small dataclass, which :mod:`.overview` shows."""

from __future__ import annotations

from dataclasses import dataclass

from bdt_mobility.simulation.ui.utils.before_after import BeforeAfter

__all__ = ["Peak", "ZoneDrops", "peak", "zone_drops"]


@dataclass(frozen=True)
class Peak:
    """The highest emissions of a time step (``value``) and that time step (``step``), without
    and with the policy."""

    value: BeforeAfter
    step: BeforeAfter


@dataclass(frozen=True)
class ZoneDrops:
    """The zones whose emissions of the day drop with the policy: how many (``down``) of all the
    ``zones``; the ``largest`` drop, ``(row, percent)`` with the row of the per-zone series, or
    ``None`` if none drops."""

    down: int
    zones: int
    largest: tuple[int, float] | None


def peak(emissions) -> Peak:
    return Peak(value=BeforeAfter(float(emissions.base.max()), float(emissions.modified.max())),
                step=BeforeAfter(int(emissions.base.argmax()), int(emissions.modified.argmax())))


def zone_drops(emissions) -> ZoneDrops:
    day = BeforeAfter(emissions.base_zone.sum(axis=1), emissions.modified_zone.sum(axis=1))
    percent = day.percent
    down = percent < 0
    row = int(percent.argmin())
    return ZoneDrops(down=int(down.sum()), zones=len(percent),
                     largest=(row, float(percent[row])) if down.any() else None)
