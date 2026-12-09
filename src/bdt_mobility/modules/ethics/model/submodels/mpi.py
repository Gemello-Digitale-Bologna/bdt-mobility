"""MPI sub-model — [H.4] MpiModel."""

from __future__ import annotations

from civic_digital_twins.dt_model import Index, Model, config, define, expose, inputs, outputs

from bdt_mobility.model.axis import AREA_AXIS, POPULATION_AXES, AreaGroupIndex

from ..utils.indicators import Case

# ---------------------------------------------------------------------------
# [H.4] MpiModel
# ---------------------------------------------------------------------------


@define("Mpi")
class MpiModel(Model):
    """Delta MPI of every group: MPI of the normalized indicators moved by the policy minus MPI
    of the baseline.

    ``x' = x · (1 + k · effect · sensibility · vulnerability)``, ``x`` a normalized indicator;
    ``mpi = Σ mpi_weight · x``. Indicators with sensibility 0 pass through.

    Parameters
    ----------
    normalized_indicators :
        Baseline normalized indicators per area, indicator and group.
    effect :
        Policy effect per area and group.
    vulnerability :
        Area vulnerability per area and group.
    mpi_weights :
        MPI weight per indicator.
    sensibility_weights :
        Sensibility weight per indicator; 0 for the indicators the policy does not move.
    k_scale :
        Overall strength of the policy effect.
    """

    @inputs
    class Inputs:
        """Inputs of :class:`MpiModel`."""

        normalized_indicators: Index
        effect: AreaGroupIndex
        vulnerability: AreaGroupIndex
        mpi_weights: Index
        sensibility_weights: Index
        k_scale: Index

    @outputs
    class Outputs:
        """Outputs of :class:`MpiModel`."""

        delta_mpi: AreaGroupIndex

    @expose
    class Expose:
        """Partial results of :class:`MpiModel`."""

        baseline_mpi: AreaGroupIndex
        modified_normalized_indicators: Index
        modified_mpi: AreaGroupIndex

    @config
    class Config:
        case: Case

    def compute(self, inputs: Inputs, config: Config) -> tuple[Outputs, Expose]:
        case = config.case
        x, w = inputs.normalized_indicators, inputs.mpi_weights
        factor = (
            1.0 + inputs.k_scale * inputs.effect * inputs.sensibility_weights * inputs.vulnerability
        )
        modified = Index(
            f"modified normalized indicators {case.name}",
            x * factor,
            axes=(AREA_AXIS, case.axis, *POPULATION_AXES),
        )
        baseline_mpi = AreaGroupIndex(f"baseline MPI {case.name}", (w * x).sum(axis=case.axis))
        modified_mpi = AreaGroupIndex(
            f"modified MPI {case.name}", (w * modified).sum(axis=case.axis)
        )
        return (
            MpiModel.Outputs(
                delta_mpi=AreaGroupIndex(f"delta MPI {case.name}", modified_mpi - baseline_mpi),
            ),
            MpiModel.Expose(
                baseline_mpi=baseline_mpi,
                modified_normalized_indicators=modified,
                modified_mpi=modified_mpi,
            ),
        )
