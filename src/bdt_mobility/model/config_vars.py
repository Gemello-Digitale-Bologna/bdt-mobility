import numpy as np
import pandas as pd
from civic_digital_twins.dt_model import DistributionIndex, Index
from scipy import stats

from bdt_mobility.model.axis import ECL_AXIS, CareWindowIndex
from bdt_mobility.modules.ethics.model.cases import ELDERLY, INCOME, MINORS

# ---------------------------------------------------------------
# Policy parameters  (I_P_*)
# ---------------------------------------------------------------
i_p_start_time = Index("start time", (pd.Timestamp("07:30:00") - pd.Timestamp("00:00:00")).total_seconds())
i_p_end_time = Index("end time", (pd.Timestamp("19:30:00") - pd.Timestamp("00:00:00")).total_seconds())
i_p_cost = Index(
    "cost per euro level",
    np.array([5.00 - e * 0.25 for e in range(7)]),
    axes=(ECL_AXIS,)
)
i_p_fraction_exempted = Index("exempted vehicles %", 0.15)
# Share of income-fragile drivers exempt on top of i_p_fraction_exempted [0-1], fragility groups only;
# whether the policy has it is unconfirmed
i_p_low_income_exempted = Index("exempted low-income drivers %", 0.0)
i_p_pt_frequency_modification = Index("modification of the actual frequency of the PT", 0.0)
i_p_pt_capillarity_modification = Index("modification of the actual capillarity of the PT", 0.0)
i_p_pt_cost_modification = Index("modification of the actual cost of the PT", 0.0)
i_p_pt_time_modification = Index("modification of the actual time difference of the PT", 0.0)

policy_params = {
    "i_p_start_time": i_p_start_time,
    "i_p_end_time": i_p_end_time,
    "i_p_cost": i_p_cost,
    "i_p_fraction_exempted": i_p_fraction_exempted,
    "i_p_low_income_exempted": i_p_low_income_exempted,
    "i_p_pt_frequency_modification": i_p_pt_frequency_modification,
    "i_p_pt_capillarity_modification": i_p_pt_capillarity_modification,
    "i_p_pt_cost_modification": i_p_pt_cost_modification,
    "i_p_pt_time_modification": i_p_pt_time_modification,
}
# ---------------------------------------------------------------
# Behavioural parameters  (I_B_*)
# ---------------------------------------------------------------
i_b_p50_cost = DistributionIndex("cost 50% threshold", stats.uniform, {"loc": 4.0, "scale": 7.0})
i_b_p50_anticipating = Index("anticipation 50% likelihood", 0.25)
i_b_p50_postponing = Index("postponement 50% likelihood", 0.5)
i_b_p50_anticipation = Index("anticipation distribution 50% threshold", 0.50)
i_b_p50_postponement = Index("postponement distribution 50% threshold", 0.50)
i_b_pt_capillarity = Index("importance level of capillarity of the pt", 4.5)
i_b_pt_frequency = Index("importance level of frequency per stop of the pt", -1.45)
i_b_pt_cost = Index("importance level of the cost of the pt", -0.30)
i_b_pt_time = Index("importance level of the time difference of the car and pt", 0.034)
# Mean income of the income-fragile over the city median [-]; from data (groups.income_ratio at
# ETHICAL_YEAR), kept in sync by tests/simulation/test_behavioral_params.py; no validation
i_b_income_ratio = Index("income ratio of the income-fragile", 0.375)
# Elasticity of the cost threshold to income [-]; the income multiplier is income_ratio^elasticity;
# placeholder, no data source (literature roughly 0.5-1, unverified); no validation
i_b_income_elasticity = Index("income elasticity of the cost threshold", 1.0)
# Multiplier on p50_cost of the groups with minors / elderly care [-]; neutral, no data; no validation
i_b_cost_multiplier_minors = Index("cost threshold multiplier of minors", 1.0)
i_b_cost_multiplier_elderly = Index("cost threshold multiplier of elderly", 1.0)
# Share of trips that can't be skipped [0-1]; minors 1 = every trip in the care windows pays
# (school can't be skipped); elderly 0.3 expert placeholder, no data source; no validation
i_b_unskippable_income = Index("unskippable share of income-fragile trips", 0.0)
i_b_unskippable_minors = Index("unskippable share of minors trips", 1.0)
i_b_unskippable_elderly = Index("unskippable share of elderly trips", 0.3)
# Share of trips that can't be moved earlier or later [0-1]; minors 1 = school times are fixed;
# no data source; no validation
i_b_unmovable_income = Index("unmovable share of income-fragile trips", 0.0)
i_b_unmovable_minors = Index("unmovable share of minors trips", 1.0)
i_b_unmovable_elderly = Index("unmovable share of elderly trips", 0.0)

behavioral_params = {
    "i_b_p50_cost": i_b_p50_cost,
    "i_b_p50_anticipating": i_b_p50_anticipating,
    "i_b_p50_postponing": i_b_p50_postponing,
    "i_b_p50_anticipation": i_b_p50_anticipation,
    "i_b_p50_postponement": i_b_p50_postponement,
    "i_b_pt_capillarity": i_b_pt_capillarity,
    "i_b_pt_frequency": i_b_pt_frequency,
    "i_b_pt_cost": i_b_pt_cost,
    "i_b_pt_time": i_b_pt_time,
    "i_b_income_ratio": i_b_income_ratio,
    "i_b_income_elasticity": i_b_income_elasticity,
    "i_b_cost_multiplier_minors": i_b_cost_multiplier_minors,
    "i_b_cost_multiplier_elderly": i_b_cost_multiplier_elderly,
    "i_b_unskippable_income": i_b_unskippable_income,
    "i_b_unskippable_minors": i_b_unskippable_minors,
    "i_b_unskippable_elderly": i_b_unskippable_elderly,
    "i_b_unmovable_income": i_b_unmovable_income,
    "i_b_unmovable_minors": i_b_unmovable_minors,
    "i_b_unmovable_elderly": i_b_unmovable_elderly,
}

# ---------------------------------------------------------------
# Ethical parameters  (I_E_*)
# ---------------------------------------------------------------
i_e_k_scale = Index("ethical k_scale", 1.0)
# Minors care windows [hour of day]: school entry, lunch and exit; assumed school times, no validation
i_e_care_start = CareWindowIndex("care window start", np.array([7.0, 12.0, 15.0]))
i_e_care_end = CareWindowIndex("care window end", np.array([9.0, 13.0, 16.0]))
# Behavior effects (fragility groups): least harm of paying for lack of alternatives [0-1];
# 0 = only the ticket burden; placeholder, not above i_e_lost_harm; no validation
i_e_forced_harm = Index("harm of a trip without alternatives", 0.0)
# Behavior effects (fragility groups): harm of a lost trip relative to a fully unacceptable fee
# [0-1]; placeholder guess, to tune (sensitivity, expert check); no validation
i_e_lost_harm = Index("harm of a lost trip", 1.0)
# Extra PT minutes over the car at which a mode shift has full harm [min]; placeholder, to tune;
# no validation
i_e_max_extra_pt_time = Index("extra PT time of a full mode shift harm", 60.0)

ethical_params = {
    "i_e_k_scale": i_e_k_scale,
    "i_e_care_start": i_e_care_start,
    "i_e_care_end": i_e_care_end,
    "i_e_forced_harm": i_e_forced_harm,
    "i_e_lost_harm": i_e_lost_harm,
    "i_e_max_extra_pt_time": i_e_max_extra_pt_time,
    "i_e_mpi_weights_elderly": ELDERLY.mpi_weights,
    "i_e_vulnerability_weights_elderly": ELDERLY.vulnerability_weights,
    "i_e_sensibility_weights_elderly": ELDERLY.sensibility_weights,
    "i_e_mpi_weights_minors": MINORS.mpi_weights,
    "i_e_vulnerability_weights_minors": MINORS.vulnerability_weights,
    "i_e_sensibility_weights_minors": MINORS.sensibility_weights,
    "i_e_mpi_weights_income": INCOME.mpi_weights,
    "i_e_sensibility_weights_income": INCOME.sensibility_weights,
}

# ---------------------------------------------------------------
# SIMULATION PARAMETERS
# ---------------------------------------------------------------
ENSEMBLE_SIZE = 100
ETHICAL_YEAR = 2023

# ---------------------------------------------------------------
# Config parameters
# ---------------------------------------------------------------
config_params = {
    "decision_strategy": "parallel", ## choices are taken sequentially or parallely? use values in ['sequential', 'parallel']
    "time_shift_strategy": "flexible", ## choice: flexibly shift their activity time (earlier or later), or fixed and predetermined time shift. use values in ['fixed', 'flexible']
    "modal_shift_option": "lpt", ## choice: if the modal shift is included, and if yes which type. use values in ['no', 'lpt', 'active', 'lpt-active']
    "policy": "cordon-based", ## choice: area-based (for impact inflow and starting) or cordon-based (for impact inflow)
    "enable_ethics": False, ## choice: build the ethics module in model/simulation (not extraction)
    ## choice: drivers split into fragility groups, ethics effects from what each group does
    ## (needs ethics extraction steps 02, 03, 04, 06); use values in [True, False]
    ## in the dashboard and the API: True offers the groups as a switch of each evaluation
    "fragility_groups": False,
}
