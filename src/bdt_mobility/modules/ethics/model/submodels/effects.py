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
# Acceptable ticket cost bounds (EUR); the midpoint is reached at the reference income.
ACCEPT_ZONE_MIN = 4.0
ACCEPT_ZONE_MAX = 7.0


def _clip(x, low, high) -> graph.Node:
    return graph.piecewise((low, x < low), (high, x > high), (x, True))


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

    ``accept = clip(midpoint · income / income_ref, ACCEPT_ZONE_MIN, ACCEPT_ZONE_MAX)``; per euro
    class ``clip(price / accept − 1, 0, 1)``: 0 below ``accept``, 1 above twice it.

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
        Income at which the acceptable cost is the midpoint.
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

        accept_cost: AreaGroupIndex
        burden_per_euro_class: Index
        burden: AreaGroupIndex

    @config
    class Config:
        case: Case

    def compute(self, inputs: Inputs, config: Config) -> tuple[Outputs, Expose]:
        label = config.case.name
        midpoint = (ACCEPT_ZONE_MIN + ACCEPT_ZONE_MAX) / 2.0
        # No reference income: the midpoint, as if every income were the reference.
        has_ref = inputs.income_ref != 0.0
        ref = graph.where(has_ref, inputs.income_ref, 1.0)
        accept = AreaGroupIndex(
            f"accept zone {label}",
            graph.where(
                has_ref,
                _clip(midpoint * inputs.income / ref, ACCEPT_ZONE_MIN, ACCEPT_ZONE_MAX),
                midpoint,
            ),
        )
        burden_ecl = Index(
            f"ticket burden per euro class {label}",
            _clip(inputs.i_p_cost / accept - 1.0, 0.0, 1.0),
            axes=(AREA_AXIS, ECL_AXIS, *POPULATION_AXES),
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
                accept_cost=accept, burden_per_euro_class=burden_ecl, burden=burden
            ),
        )
