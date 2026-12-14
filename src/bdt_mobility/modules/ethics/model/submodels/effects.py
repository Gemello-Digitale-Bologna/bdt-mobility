"""Policy effect sub-models — [H.2] CareTimeEffectModel, [H.2] TicketBurdenEffectModel.

Every effect model outputs the effect per area and group (``AreaGroupIndex``).
"""

from __future__ import annotations

from civic_digital_twins.dt_model import (
    ConstIndex,
    Index,
    Model,
    config,
    define,
    expose,
    inputs,
    outputs,
)
from civic_digital_twins.dt_model.engine.frontend import graph

from bdt_mobility.model.axis import (
    AREA_AXIS,
    CARE_WINDOW_AXIS,
    ECL_AXIS,
    POPULATION_AXES,
    AreaGroupIndex,
    CareWindowIndex,
    EclIndex,
)

from ..utils.indicators import Case

SECONDS_PER_HOUR = 3600.0
MAX_AVAILABILITY_HOURS = 6.0
# Share of the care windows covered by the policy window, raised to this exponent.
OVERLAP_EXPONENT = 0.7
# Overlap factor without overlap or without care windows.
OVERLAP_FALLBACK = 0.2
# Acceptable ticket cost band (EUR) at the reference income, scaled by income per area. Same range as
# transport's p50_cost, U(4, 11): there the uncertainty on one city-wide median, here the spread across people.
ACCEPT_ZONE_MIN = 4.0
ACCEPT_ZONE_MAX = 11.0


def _clip(x, low, high) -> graph.Node:
    return graph.piecewise((low, x < low), (high, x > high), (x, True))


def _band_burden_per_euro_class(label: str, cost, income, income_ref) -> Index:
    """Burden of the ticket per area, euro class and group, on the acceptable band scaled by income:
    0 up to ``ACCEPT_ZONE_MIN · r``, 1 from ``ACCEPT_ZONE_MAX · r``, linear in between,
    ``r = income / income_ref`` (not clipped)."""
    # No reference income: ratio 1, as if every income were the reference.
    has_ref = income_ref != 0.0
    ratio = graph.where(has_ref, income / graph.where(has_ref, income_ref, 1.0), 1.0)
    low = ACCEPT_ZONE_MIN * ratio
    width = (ACCEPT_ZONE_MAX - ACCEPT_ZONE_MIN) * ratio
    # No income: any fee is fully unaffordable
    return Index(
        f"ticket band burden per euro class {label}",
        graph.where(
            width > 0.0, _clip((cost - low) / graph.where(width > 0.0, width, 1.0), 0.0, 1.0), 1.0
        ),
        axes=(AREA_AXIS, ECL_AXIS, *POPULATION_AXES),
    )


# ---------------------------------------------------------------------------
# [H.2] CareTimeEffectModel
# ---------------------------------------------------------------------------


@define("CareTimeEffect")
class CareTimeEffectModel(Model):
    """Care-time stress: ``overlap · (1 - flexibility) · median shift hours``, the same in every
    area and group.

    ``overlap`` is the share of the care windows covered by the policy window, raised to
    ``OVERLAP_EXPONENT``; ``OVERLAP_FALLBACK`` when there is no overlap, or always with
    ``fixed_overlap`` (a case without care windows). ``flexibility`` is the mean availability to
    postpone and to anticipate, each ``clip(hours / MAX_AVAILABILITY_HOURS, 0, 1)``.

    Parameters
    ----------
    i_p_start_time, i_p_end_time :
        Policy window, in seconds from midnight.
    i_b_p50_postponing, i_b_p50_anticipating :
        Availability to postpone / anticipate a trip, in hours.
    i_b_p50_postponement, i_b_p50_anticipation :
        Median postponement / anticipation, in hours.
    i_e_care_start, i_e_care_end :
        Daily care windows, in hours.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`CareTimeEffectModel`."""

        i_p_start_time: Index
        i_p_end_time: Index
        i_b_p50_postponing: Index
        i_b_p50_anticipating: Index
        i_b_p50_postponement: Index
        i_b_p50_anticipation: Index
        i_e_care_start: CareWindowIndex
        i_e_care_end: CareWindowIndex

    @outputs
    class Outputs:
        """Outputs of :class:`CareTimeEffectModel`."""

        effect: AreaGroupIndex

    @expose
    class Expose:
        """Partial results of :class:`CareTimeEffectModel`."""

        overlap_factor: Index
        flexibility: Index
        median_shift_hours: Index

    @config
    class Config:
        case: Case
        # On: no care windows; the overlap is OVERLAP_FALLBACK.
        fixed_overlap: bool = False

    def compute(self, inputs: Inputs, config: Config) -> tuple[Outputs, Expose]:
        label = config.case.name
        start = inputs.i_p_start_time / SECONDS_PER_HOUR
        end = inputs.i_p_end_time / SECONDS_PER_HOUR

        if not config.fixed_overlap:
            lo = graph.where(start > inputs.i_e_care_start, start, inputs.i_e_care_start)
            hi = graph.where(end < inputs.i_e_care_end, end, inputs.i_e_care_end)
            covered = CareWindowIndex(
                f"care window covered hours {label}",
                graph.where(hi > lo, hi - lo, 0.0),
            )
            overlap = Index(
                f"care window overlap {label}",
                covered.sum(axis=CARE_WINDOW_AXIS)
                / (inputs.i_e_care_end - inputs.i_e_care_start).sum(axis=CARE_WINDOW_AXIS),
            )
            overlap_factor = Index(
                f"care window overlap factor {label}",
                graph.where(overlap > 0.0, overlap**OVERLAP_EXPONENT, OVERLAP_FALLBACK),
            )
        else:
            overlap_factor = ConstIndex(f"care window overlap factor {label}", OVERLAP_FALLBACK)

        def availability(hours: Index) -> graph.Node:
            return _clip(hours / MAX_AVAILABILITY_HOURS, 0.0, 1.0)

        flexibility = Index(
            f"flexibility {label}",
            (availability(inputs.i_b_p50_postponing) + availability(inputs.i_b_p50_anticipating))
            / 2.0,
        )
        median_hours = Index(
            f"median shift hours {label}",
            (inputs.i_b_p50_postponement + inputs.i_b_p50_anticipation) / 2.0,
        )
        stress = overlap_factor * (1.0 - flexibility) * median_hours
        return (
            CareTimeEffectModel.Outputs(
                effect=AreaGroupIndex(
                    f"care time stress {label}", stress.broadcast(AREA_AXIS, *POPULATION_AXES)
                ),
            ),
            CareTimeEffectModel.Expose(
                overlap_factor=overlap_factor,
                flexibility=flexibility,
                median_shift_hours=median_hours,
            ),
        )


# ---------------------------------------------------------------------------
# [H.2] TicketBurdenEffectModel
# ---------------------------------------------------------------------------


@define("TicketBurdenEffect")
class TicketBurdenEffectModel(Model):
    """Ticket burden per area and group, averaged over euro classes and net of the exempt share.

    Per euro class the band burden (:func:`_band_burden_per_euro_class`): 0 up to
    ``ACCEPT_ZONE_MIN · r``, 1 from ``ACCEPT_ZONE_MAX · r``, ``r = income / income_ref``.

    Parameters
    ----------
    i_p_cost :
        Ticket cost per euro class.
    euro_class_split :
        Fleet share per euro class.
    income :
        Income per area and group, before normalization.
    exempt_share :
        Share of exempt families per area and group, before normalization.
    income_ref :
        Income at which the acceptable band is ``ACCEPT_ZONE_MIN``–``ACCEPT_ZONE_MAX`` (r = 1).
    """

    @inputs
    class Inputs:
        """Inputs of :class:`TicketBurdenEffectModel`."""

        i_p_cost: EclIndex
        euro_class_split: EclIndex
        income: AreaGroupIndex
        exempt_share: AreaGroupIndex
        income_ref: Index

    @outputs
    class Outputs:
        """Outputs of :class:`TicketBurdenEffectModel`."""

        effect: AreaGroupIndex

    @expose
    class Expose:
        """Partial results of :class:`TicketBurdenEffectModel`."""

        burden_per_euro_class: Index
        burden: AreaGroupIndex

    @config
    class Config:
        case: Case

    def compute(self, inputs: Inputs, config: Config) -> tuple[Outputs, Expose]:
        label = config.case.name
        burden_ecl = _band_burden_per_euro_class(
            label, inputs.i_p_cost, inputs.income, inputs.income_ref
        )
        burden = AreaGroupIndex(
            f"ticket burden {label}",
            (burden_ecl * inputs.euro_class_split).sum(axis=ECL_AXIS),
        )
        return (
            TicketBurdenEffectModel.Outputs(
                effect=AreaGroupIndex(
                    f"ticket burden net of exempt {label}", burden * (1.0 - inputs.exempt_share)
                ),
            ),
            TicketBurdenEffectModel.Expose(
                burden_per_euro_class=burden_ecl, burden=burden
            ),
        )
