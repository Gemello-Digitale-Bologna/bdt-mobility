__all__ = [
    "ENSEMBLE_SIZE",
    "ETHICAL_YEAR",
    "MOBILITY_FUNCTIONS",
    "MobilityModel",
    "behavioral_params",
    "compute_group_kpis",
    "compute_kpis",
    "config_params",
    "ethical_params",
    "evaluate_model",
    "fold_cost_overrides",
    "policy_params",
]

# Imported lazily: the transport/ethics sub-models import `bdt_mobility.model.axis`, and
# config_vars imports the ethics cases, so an eager import here would be circular.
_LAZY = {
    "config_vars": {
        "ENSEMBLE_SIZE",
        "ETHICAL_YEAR",
        "behavioral_params",
        "config_params",
        "ethical_params",
        "policy_params",
    },
    "model": {
        "MOBILITY_FUNCTIONS",
        "MobilityModel",
        "compute_group_kpis",
        "compute_kpis",
        "evaluate_model",
        "fold_cost_overrides",
    },
}


def __getattr__(name):
    for module, names in _LAZY.items():
        if name in names:
            from importlib import import_module

            return getattr(import_module(f".{module}", __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
