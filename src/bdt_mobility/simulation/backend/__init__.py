"""Computation backend of the mobility model — see ``docs/simulation/architecture.md``.

``MobilityBackend``, ``MobilityEvaluator`` and ``MobilityModelOutput`` are imported
lazily: ``bdt_mobility.simulation.backend.output`` and ``.errors`` must stay importable
without loading the model or ``civic_digital_twins`` (the HTTP-driven dashboard uses
them).
"""

__all__ = ["MobilityBackend", "MobilityEvaluator", "MobilityModelOutput"]


def __getattr__(name):
    if name == "MobilityBackend":
        from .backend import MobilityBackend

        return MobilityBackend
    if name in ("MobilityEvaluator", "MobilityModelOutput"):
        from . import evaluator

        return getattr(evaluator, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
