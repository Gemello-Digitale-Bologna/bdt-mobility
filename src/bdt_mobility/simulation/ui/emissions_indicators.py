"""Emissions indicators of the dashboard, from the traffic and emissions series of the output.

A trial, to validate with the transport group: the model computes the emissions as traffic times
the mean emission factor of the fleet in circulation (from its euro classes, which the policy
changes); the factor is read back here as emissions / traffic per time step, to split the change
of the emissions into the part due to fewer vehicles and the part due to a cleaner fleet. Plain
numpy on the output, without the model.
"""

from __future__ import annotations

import numpy as np

__all__ = ["STEP_MINUTES", "emission_effects", "peak", "step_time"]

#: Minutes of a time step of the series.
STEP_MINUTES = 5


def _factor(emissions, traffic):
    """Emission factor per time step: emissions per circulating vehicle, 0 without traffic."""
    emissions, traffic = np.asarray(emissions, dtype=float), np.asarray(traffic, dtype=float)
    return np.divide(emissions, traffic, out=np.zeros_like(emissions), where=traffic > 0)


def emission_effects(traffic, emissions) -> dict:
    """Change of the emissions over the day (``total``) split into the ``traffic`` effect (the
    change of traffic at the factor without the policy) and the ``fleet`` effect (the change of
    the factor on the traffic with the policy); ``factor``: the mean factor without and with the
    policy over the ``steps`` where it changes (a ``(first, last)`` pair, or ``None``).
    ``traffic`` and ``emissions`` are the ``MetricSeries`` of the output."""
    base_factor = _factor(emissions.base, traffic.base)
    modified_factor = _factor(emissions.modified, traffic.modified)
    traffic_effect = float((base_factor * (traffic.modified - traffic.base)).sum())
    fleet_effect = float((traffic.modified * (modified_factor - base_factor)).sum())
    changed = np.flatnonzero(~np.isclose(modified_factor, base_factor, rtol=1e-9, atol=0))
    steps = (int(changed[0]), int(changed[-1])) if len(changed) else None
    window = changed if len(changed) else slice(None)
    return dict(total=float(emissions.modified.sum() - emissions.base.sum()),
                traffic=traffic_effect, fleet=fleet_effect, steps=steps,
                factor=(float(base_factor[window].mean()), float(modified_factor[window].mean())))


def peak(emissions) -> dict:
    """The highest emissions of a time step without and with the policy (``before``, ``after``)
    and their time steps."""
    return dict(before=float(emissions.base.max()), after=float(emissions.modified.max()),
                before_step=int(emissions.base.argmax()),
                after_step=int(emissions.modified.argmax()))


def step_time(step) -> str:
    """``HH:MM`` of the start of a time step."""
    minutes = step * STEP_MINUTES
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
