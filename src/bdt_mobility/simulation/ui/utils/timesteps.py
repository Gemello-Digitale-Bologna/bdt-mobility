"""The time steps of the series of the output: one value every 5 minutes over the day.

Conversions between the step of a series, its time of day and seconds since midnight (the unit
of the model's time parameters).
"""

import numpy as np
import pandas as pd

__all__ = ["LABELS", "SECONDS", "STEPS", "STEP_MINUTES", "step_time", "to_number", "to_time"]

#: Minutes of a time step.
STEP_MINUTES = 5
#: Time steps of a day.
STEPS = 24 * 60 // STEP_MINUTES
#: Start of each step, in seconds since midnight.
SECONDS = np.arange(STEPS) * STEP_MINUTES * 60
#: ``HH:MM`` of each step (the rows of the CSV of a series).
LABELS = [f"{s // 3600:02d}:{s // 60 % 60:02d}" for s in SECONDS]


def step_time(step) -> str:
    """``HH:MM`` of the start of a time step."""
    return LABELS[step]


def to_time(seconds):
    """A time of the day (a ``datetime``, as the time sliders take it) from seconds."""
    return pd.Timestamp('00:00:00').to_pydatetime() + pd.Timedelta(seconds=seconds)


def to_number(time):
    """Seconds since midnight of a time of the day of :func:`to_time`."""
    return (time - pd.Timestamp('00:00:00')).total_seconds()
