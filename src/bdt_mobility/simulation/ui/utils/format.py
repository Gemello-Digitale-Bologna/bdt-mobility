"""Numbers in the format of the language, and changes in words: against the scenario without the
policy (the overview) or against a reference scenario (the comparison)."""

from typing import NamedTuple

from bdt_mobility.simulation.ui.i18n import get_lang, t

__all__ = ["ComparisonRow", "change", "fmt", "percent", "percent_change"]


def fmt(x, decimals=0, *, sign=False):
    """``x`` with the separators of the language (``1.234,5`` in Italian); ``sign`` shows ``+``.
    The minus stays ASCII: ``st.metric`` reads the direction of a delta from it."""
    s = f"{x:{'+' if sign else ''},.{decimals}f}"
    if get_lang() == "it":
        s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    return s


def percent(part, whole):
    """``part`` in percent of ``whole``; 0 without a whole."""
    return 100 * part / whole if whole else 0.0


def percent_change(base, modified):
    """The change from ``base`` to ``modified`` in percent, signed: ``-7,3%``."""
    return f"{fmt(percent(modified - base, base), 1, sign=True)}%"


def change(a, b, unit, decimals, better, in_percent=True):
    """``(text, tone)`` of the change from ``a`` to ``b``: in percent (if ``in_percent``) and in
    ``unit`` (if not ``None``), "unchanged" within the rounding of ``decimals``; ``better``: 1 if
    a higher value is better, -1 if a lower one; the tone is 1 for the better, -1 for the worse,
    0 unchanged."""
    d = round(b - a, decimals)
    if d == 0:
        return t("comparison_unchanged"), 0
    parts = ([percent_change(a, b)] if in_percent and a else []) + (
        [f"{fmt(d, decimals, sign=True)} {unit}"] if unit is not None else [])
    text = f"{parts[0]} ({parts[1]})" if len(parts) == 2 else parts[0]
    return text, better if d > 0 else -better


class ComparisonRow(NamedTuple):
    """A row of the comparison table: an ``indicator`` of a ``dimension``, its value in the
    ``reference`` and in the ``scenario``, the ``change`` and its ``tone`` (see :func:`change`)."""

    dimension: str
    indicator: str
    reference: str
    scenario: str
    change: str
    tone: int
