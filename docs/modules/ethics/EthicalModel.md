# Ethical model

The ethical model estimates how much the access policy changes the fragility of three populations
(elderly, families with minors, low income), area by area and for each gender × citizenship group.
Its result is **ΔMPI**: the fragility index with the policy minus the index without it.

This document covers the model as a whole, the reasons behind its modelling choices, and how to change each part. Paths are relative to
`src/bdt_mobility/modules/ethics/model/` unless they start with `src/` or `docs/`.

Figures are computed on the 2023 data (data tag `saragozza`) with the default policy: access regulated from 7:30 to
19:30, ticket from 3.50 to 5 EUR by euro class. They change with new data.

| To… | Read |
| --- | --- |
| understand what the model says | 1 Terms, 2 How the model works, 3 A worked example, 4 Reading ΔMPI, 10 Known limits |
| discuss or calibrate its assumptions | 5 Modelling choices, 6 Indicators and assumed values, Appendix A |
| change the code | 7 File organization, 8 Changing the model, 9 Reading results in code |

## 1. Terms

| Term | Meaning |
| --- | --- |
| **area**, **zone** | Statistical area, where data is measured; simulation zone, where results are shown |
| **case** | A fragile population and its indicators: `elderly`, `minors`, `income` |
| **indicator** | One aspect of fragility, as a share or an amount |
| **structural** indicator | Measured per area from administrative data (e.g. share of residents over 80). Describes the area; the policy does not change it |
| **perceived** indicator | Answer to the city's quality of life survey (e.g. share of people who find caring hard), one value for the whole city per gender. The policy moves it |
| **axis**, **group** | A population dimension (gender, citizenship); a group is one value on each axis, e.g. women / foreign. `TOTAL` is everyone. Each indicator is measured on one or more axes |
| **effect** | How hard the policy hits a case: **care time** (the policy hours overlap the hours of care) or **ticket burden** (the price against what the group can afford) |
| **sensibility** | How much the effect moves a perceived indicator |
| **vulnerability** (`v`) | How much an area feels the effect more than the average area, from its structural indicators |
| **MPI** | Multidimensional Poverty Index: weighted mean of the normalized indicators of a case; higher is more fragile. Not the Mazziotta-Pareto Index, also abbreviated MPI |
| **ΔMPI** | MPI with the policy minus MPI without it, per area and group, then per zone |
| **fragility level** | Very Low … Very High: where an MPI sits compared with the spread of the MPI over the areas |
| **covered** | The zones with residents of a group, where ΔMPI is defined |

## 2. How the model works

In words: the policy creates an effect, time pressure on carers or the price of the ticket. The effect raises the
perceived indicators (for example, more people find caring hard), and more so in structurally vulnerable areas. The
MPI of each area and group is computed before and after; ΔMPI is the difference, carried from the statistical areas to
the simulation zones.

Each case runs the same chain of sub-models, all in `submodels/` (the labels `[H.n]` are those of the code):

```
indicators ─► [H.1] Normalization ─► x, around 100 at the city average (structural)
policy     ─► [H.2] Effect        ─► care time (elderly, minors) or ticket burden (income)
x          ─► [H.3] Vulnerability ─► v, 1 for the average area (care cases only)
x, effect, v ► [H.4] Mpi          ─► x' = x · (1 + k · effect · sensibility · v)
                                     MPI = Σ mpi_weight · x,  before and after
MPI        ─► [H.6] MpiLevels     ─► thresholds of the five fragility levels
ΔMPI, MPI  ─► [H.5] Projection    ─► from areas to zones
```

The whole model reduces to one line, useful to predict what a change will do:

```
ΔMPI = k · effect · v · Σ mpi_weight · sensibility · x        (over the perceived indicators)
```

Where `k` is the overall strength of the effect, `effect` is the care time or ticket burden, `v` is the vulnerability
of the area, `mpi_weight` is the weight of each indicator in the MPI, `sensibility` is the weight of each perceived
indicator in the effect, and `x` is the normalized value of each perceived indicator. The sum is over the perceived
indicators only, because structural ones do not change with the policy.

## 3. A worked example

Women in area 14 (10,349 residents), minors case, default policy. Each step can be read from `m.ethical.expose.minors`
(section 9).

**1. Normalize the structural indicators.** Each becomes a score around 100, the city average (section 5). Perceived
indicators stay as they are.

| Indicator | Type | Women, area 14 | Score `x` | MPI weight | Vulnerability |
| --- | --- | --- | --- | --- | --- |
| `minori1gen` | structural | 2.6% | 91.6 | 1/8 | 0.30 |
| `single_parents_14y` | structural | 27.5% | 127.0 | 1/8 | 0.10 |
| `single_parents_18y` | structural | 28.2% | 122.1 | 1/8 | 0.10 |
| `perc_family_minors_14y` | structural | 13.7% | 106.6 | 1/32 | 0.15 |
| `perc_family_minors_18y` | structural | 16.7% | 101.9 | 1/32 | 0.10 |
| `perc_minors_soc_service` | structural | 35.8% | 148.8 | 1/16 | 0.05 |
| `care_load` | perceived | 21.8 (city, women) | 21.8 | 1/6 | – |
| `care_difficulty` | perceived | 13.6 | 13.6 | 1/6 | – |
| `care_on_their_own` | perceived | 12.5 | 12.5 | 1/6 | – |

**2. Baseline MPI.** The weighted sum of the scores is **66.4**. The thresholds of the levels are 54.1, 55.4, 58.2 and
59.6, so the area is **Very High** for women.

**3. Effect of the policy.** The policy covers 3.5 of the 4 hours of care (7-9, 12-13, 15-16): overlap 0.875, raised
to 0.7, gives 0.91. Drivers are willing to move a trip by 0.5 hours later or 0.25 hours earlier, out of 6: flexibility
0.06. The median shift is 0.5 hours. Effect: 0.91 × (1 − 0.06) × 0.5 = **0.43**, the same for every area and group.

**4. Vulnerability.** The weighted sum of the structural scores, with the vulnerability weights, is 86.0. The average
area of the whole population scores 81.6, so **v = 1.05**: women in area 14 feel the policy 5% more than the average.

**5. Move the perceived indicators.** Each is multiplied by 1 + k · effect · sensibility · v, with k = 1: `care_load`
goes from 21.8 to 31.6 (+45%), `care_difficulty` from 13.6 to 19.1, `care_on_their_own` from 12.5 to 17.0.

**6. ΔMPI.** The MPI with the policy is 69.7, so **ΔMPI = 3.3**. The area was already Very High and stays there: the
level does not change.

**7. From the area to the zones.** Area 14 lies half in zone 97 and half in zone 54. Each zone takes the mean of its
areas, weighted by the share of each area and its residents: zone 97 is almost all area 14, so its ΔMPI is also 3.3.

## 4. Reading ΔMPI

- **ΔMPI is in MPI points and is never negative.** Every effect is a burden: 0 means the policy does not touch the
  case, and a lower ΔMPI is a better policy for that population.
- **Compare ΔMPI within a case, not across cases.** With the default policy the mean ΔMPI is 0.20 for elderly, 2.7
  for minors and 0.005 for income. The cases have different effects: care time is in hours, and elderly has a fixed
  overlap (effect 0.09 against 0.43 for minors); the ticket burden goes from 0 to 1, and with the default prices it is
  above zero in only 12 of 81 areas for the total group.
- **Groups of the same case can be compared**: they share one scale. A higher ΔMPI comes from a higher perceived
  indicator (women carry more of the care) or a higher vulnerability.
- **Areas differ only through vulnerability** (care cases) **or income** (ticket burden): survey answers are the same
  everywhere.
- **The size is relative to the MPI**: for minors, ΔMPI is about 5% of the MPI, for elderly 0.4%.
- **Levels show position, not change.** A ΔMPI of 3.3 leaves area 14 at Very High. In the minors case, levels mostly
  separate women from men (section 10).

## 5. Modelling choices

### Structure

**Three cases, because mobility policies reach them in different ways.** The city's quality of life survey covers all
three, by gender. Carers of minors and of the elderly are bound by time, low-income people by the price. They are
separate so that an effect on one is not hidden by the others.

**Structural and perceived indicators have different roles.** Structural ones describe the area and
can make it more vulnerable; perceived ones are what the policy moves. A policy does not change how many
people over 80 live in an area, but it can make caring for them harder. The types enforce the rule:
only a perceived indicator has a `sensibility`, only a structural one has a `vulnerability`.
Vulnerability amplifies the effect of the policy on the MPI.

**Each indicator is declared in one line**, with its source, weights and direction, so a weight can always
be traced to the data it applies to.

**Groups are positions on axes, computed together.** Gender and citizenship are axes of every array, so one model
covers all groups. The split is there because an average hides who is affected: women carry more of the care, and
gender and citizenship both weigh on income. Both axes have two values because the data does. Citizenship measures
exposure to structural disadvantage, not a fragility of the person. `TOTAL` is a position with its own data column:
never sum along a population axis. An indicator not measured on an axis repeats its value there: elderly has no
citizenship data, so its results are the same for Italians and foreigners.

**Indicators and weights are model inputs; the normalization is configuration.** The first two are what a
scenario needs to change without rebuilding the model. The technique is a methodological choice, fixed
for all runs.

### Normalization

Structural indicators have different units (shares, euros) and need a common scale before they are summed. The model
uses `reference_range`:

```
x = 100 + 100 · (value − city average) / (highest value − lowest value)        (− instead of + for income)
```

The average is that of the whole population, weighted by residents. Highest and lowest are taken over all areas **and
all groups**, in the simulated year (`ETHICAL_YEAR`, 2023). Higher is always more fragile: income is marked `inverse`,
so its sign is flipped.

**Why this technique.** It is the method already used in other statistical studies on Bologna, so its scores are read
in a familiar way. The city's own fragility study (*Fragilità demografica, sociale ed economica nelle aree statistiche
del comune di Bologna*, 2023 data) also sets 100 at the city value and scales by the minimum and maximum (AMPI, Adjusted
Mazziotta-Pareto Index). The values cannot be compared with the published ones, because here:

- average and range come from one year (the first version of the model pooled 2021-2023); the study takes the city
  value of 2019 and the range of 2019-2023. Its earlier editions also compared areas only with the average of the same
  year;
- the range also covers the population groups, and is 100 points wide; the study's scores go roughly from 70 to 130;
- the MPI is a plain weighted mean, without the AMPI penalty for uneven indicators. The project planned the penalty only
  for a global index across the three cases, which this module does not compute.

**How to read a score**

- **100 is the city average**, not a good or a bad value.
- **The distance from 100 is a share of the gap between the two extremes**, not a percentage of the average. For
  `ultra80` the average is 9.2% and the extremes are 2.2% and 15.0%. The oldest area scores 146: it is above the
  average by 46% of the gap, while its share of over-80s is 64% higher than the average.
- **Scores have no fixed bounds.** Lowest and highest are 100 points apart, but not centred on 100: 46 and 146 for
  `ultra80`, 20 and 120 for `soli_65`.
- **In the MPI, the weight is the most an indicator can separate two areas**: with weight 1/8, 12.5 points between the
  lowest and the highest.

**What it implies**, in short (details, alternatives and measured effects in Appendix A):

- **All groups share one scale**, so a woman's and a man's 120 mean the same and differences between groups stay
  visible.
- **The scale is fixed in a scenario**: results of different policies compare directly. It is computed again with new
  data or another year, so scores of different data versions do not compare.
- **ΔMPI depends on it only through vulnerability**; the ΔMPI of income does not depend on it at all.

Perceived indicators are not normalized (`as_is`): they are already percentages, with one city-wide value per gender.

### Effects

**Care time (elderly, minors)**: `overlap · (1 − flexibility) · median shift hours`. The policy weighs more
when it covers the hours of care, when people cannot move their trips, and when the shift is long. Flexibility
and shift come from the transport model's behavioural parameters (`i_b_*`), so both models assume the same behaviour.
- *Minors*: the overlap is the share of school entry, lunch and exit hours covered by the policy, raised to 0.7:
  with an exponent below 1, a partial overlap weighs more than its share.
- *Elderly*: no care windows are defined, so the overlap is a constant (`fixed_overlap=True`).

**Ticket burden (income)**: the ticket is compared with an acceptable cost, proportional to **the income of each
group** and kept between 4 and 7 EUR. The burden is 0 up to the acceptable cost and 1 from twice that cost, averaged
over the fleet's euro classes. It is then reduced by the share of families below 60% of the median income
(`perfam_r60`), assumed exempt. Vulnerability is 1 to avoid counting it twice: the income of each area
and group is already in the acceptable cost.

### Vulnerability, levels and zones

**Vulnerability is relative to the average area of the whole population**, not of each group. Otherwise every
group would average 1 and structural differences between groups would never reach ΔMPI.

**Fragility levels** (0 Very Low … 4 Very High) use the thresholds `centre − σ, − 0.5σ, + 0.5σ, + σ`. The centre is
the MPI of an average area; σ is the spread of the baseline MPI over the areas. The thresholds are the same for every
group and for the MPI before and after the policy, so levels can be compared (but see section 4 and the limits in
section 10). The dashboard does not show them yet.

**A zone is the mean of its areas, weighted by overlap share × residents of the group.** A plain sum would grow
with the surface of the zone. `covered` marks the zones with residents of the group: elsewhere 0 means "no data",
not "no change".

### Data

- **Income** is the real median income by gender and citizenship, instead of a family income with an assumed pay gap.
- **Lone parents**: the total is the mean of mothers and fathers, to stay on the scale of each. For
  `single_parents_18y`, citizenship is that of the minors.
- **Missing values** take the resident-weighted mean of the year, with a warning. Zero would read as "not fragile at
  all" and stretch the range of every other area. Missing columns or residents stop the run.
- **Coarser sources** are copied to the areas they contain: social services by district (*quartiere*), family
  structure by *zona*. Areas in the same district share those values.
- **Survey answers on care** are given among carers, so they are multiplied by the share of carers to refer to
  everyone. The two age bands of minors are summed.

## 6. Indicators and assumed values

> The weights below and the constants in the second table are **assumptions**.

Groups: G = gender, C = citizenship. Structural indicators are measured per area and are not moved by the policy;
perceived ones are survey answers, the same in every area, and are what the policy moves.

| Case | Indicator | Type | Meaning | Groups | MPI weight | Vulnerability | Sensibility |
| --- | --- | --- | --- | --- | --- | --- | --- |
| elderly | `ultra80` | structural | residents aged 80 and over | – | 1/8 | 0.20 | – |
| | `soli_65` | structural | residents aged 65+ living alone | – | 1/8 | 0.15 | – |
| | `perfragsan` | structural | elderly with high health fragility | – | 1/8 | 0.50 | – |
| | `perc_elderly_soc_service` | structural | social service users among residents 65+ | – | 1/8 | 0.15 | – |
| | `care_load` | perceived | people caring for an elderly person | G | 1/8 | – | 1.0 |
| | `care_difficulty` | perceived | … who find it heavy or very heavy | G | 1/8 | – | 0.8 |
| | `care_time` | perceived | … who do it every day | G | 1/8 | – | 0.6 |
| | `care_on_their_own` | perceived | … who do it alone | G | 1/8 | – | 0.9 |
| minors | `minori1gen` | structural | minors in lone-parent families | – | 1/8 | 0.30 | – |
| | `single_parents_14y` | structural | lone parents, families with children under 14 | G | 1/8 | 0.10 | – |
| | `single_parents_18y` | structural | lone parents, families with children under 18 | G, C | 1/8 | 0.10 | – |
| | `perc_family_minors_14y` | structural | families with children under 14 | – | 1/32 | 0.15 | – |
| | `perc_family_minors_18y` | structural | families with children under 18 | – | 1/32 | 0.10 | – |
| | `perc_minors_soc_service` | structural | families served by social services | – | 1/16 | 0.05 | – |
| | `care_load`, `care_difficulty`, `care_on_their_own` | perceived | as above, for minors | G | 1/6 each | – | 1.0, 0.9, 0.8 |
| income | `peraffit` | structural | rented homes | – | 1/8 | – | – |
| | `perfam_r60` | structural | families below 60% of the median income | – | 1/8 | – | – |
| | `bil` | structural | people with low work intensity | – | 1/8 | – | – |
| | `median_income` | structural | median declared income (inverse) | G, C | 1/8 | – | – |
| | `struggle`, `last_year`, `at_least_one_difficulty` | perceived | economic difficulty in the survey | G | 1/4, 1/8, 1/8 | – | 0.40, 0.30, 0.25 |

| Constant | Value | Role |
| --- | --- | --- |
| `i_e_k_scale` | 1 | overall strength of the effect, all cases |
| `i_e_care_start`, `i_e_care_end` | 7-9, 12-13, 15-16 | care windows of minors |
| `OVERLAP_EXPONENT`, `OVERLAP_FALLBACK` | 0.7, 0.2 | curve of the overlap; value without overlap, and for elderly |
| `MAX_AVAILABILITY_HOURS` | 6 | availability to move a trip that counts as full flexibility |
| `ACCEPT_ZONE_MIN`, `ACCEPT_ZONE_MAX` | 4, 7 EUR | bounds of the acceptable cost; 5.5 at the city's mean income |
| `LEVEL_OFFSETS` | ±0.5, ±1 | level thresholds, in σ |

Names in capitals are in `submodels/effects.py`, except `LEVEL_OFFSETS` in `submodels/mpi_levels.py`; `i_e_*` in
`src/bdt_mobility/model/config_vars.py`.

## 7. File organization

The ethical model is split across several files. The entrypoint is `ethical_model.py`.

| File | Holds |
| --- | --- |
| `cases.py` | The declared cases: indicators, sources, weights. **Most changes start here** |
| `utils/indicators.py` | The types `StructuralIndicator`, `PerceivedIndicator`, `Case` |
| `utils/normalization.py` | The normalization techniques |
| `utils/data_loader.py` | `load_indicators` (extraction outputs → one table per case), area-to-zone crosswalk |
| `submodels/effects.py` | The two effects and their constants |
| `submodels/care_ethical_model.py`, `submodels/ticket_burden_ethical_model.py` | The chain above, for each type of case |
| `ethical_model.py` | `EthicalModel`, which builds the three cases, and the functions that read results |

Outside the module: `src/bdt_mobility/model/axis.py` (population axes), `config_vars.py` (the `i_e_*`
parameters) and `model.py` (data loading and wiring). The module is off by default: set `enable_ethics`
in `config_params`.

## 8. Changing the model

### Scenarios: no change to the model

The dashboard does not currently expose any ethical parameter: its scenarios change only the policy, the behaviour and
public transport (`src/bdt_mobility/simulation/backend/parameters.py`). Indicators, weights and `i_e_k_scale` are
changed from Python, by overriding a root input when evaluating `m`, a `MobilityModel` built with `enable_ethics`.
Weights have one value per indicator, in the order of `case.labels`.

```python
import numpy as np
from bdt_mobility.model.model import evaluate_model
from bdt_mobility.modules.ethics.model import ELDERLY

indicators = m.inputs.ethical_indicators["elderly"]          # (area, indicator, gender, citizenship)
more_alone = np.array(indicators.concrete_default)
more_alone[:, ELDERLY.labels.index("soli_65")] *= 1.1        # what if 10% more elderly lived alone?

result = evaluate_model(m, {indicators: more_alone, m.inputs.i_e_k_scale: 1.5})
```

The same works for `i_e_{mpi,vulnerability,sensibility}_weights_{case}` (income has no vulnerability weights),
`i_e_care_start` and `i_e_care_end`.

### Extensions: code change

| To… | Do this |
| --- | --- |
| **change a default weight** | Edit the indicator in `cases.py`. The MPI weights of a case must sum to 1 (tested) |
| **add an indicator** | 1. Add a line to the case in `cases.py` and rebalance the weights. 2. Write its columns in the extraction step of its `source`: `name`, plus `name_female`, `name_female_stranieri`, … for its `axes`. For a perceived one, add it to the survey dictionary in `step_01_reference_tables.py`. 3. Rerun the step |
| **change or add a normalization** | Pass `normalization=` to `EthicalModel.Config` in `MobilityModel.compute`; it applies to every case. A new technique is a function `(data, indicator, year) -> Scale(base, center, span)` in `utils/normalization.py` |
| **change the year** | Set `ETHICAL_YEAR`; check that `MIN_YEAR` and `MAX_YEAR` in `src/bdt_mobility/modules/ethics/extraction/parameters.py` include it |
| **add an effect** | Write a sub-model in `submodels/effects.py` that outputs an `AreaGroupIndex`, and a case model that uses it, modelled on `TicketBurdenEthicalModel` |
| **add a case** | 1. `Case` in `cases.py`, added to `CASES`; a new survey category also goes in `CATEGORIES` of step_01. 2. Its weights in `ethical_params` and in the `Inputs` of `MobilityModel` and `EthicalModel`. 3. Its model in `EthicalModel.compute`, `Outputs` and `Expose`. 4. Its weights passed in `MobilityModel.compute`. 5. Label `ethical_case_{case}` in `i18n` |
| **add a population axis** | 1. Axis and `IntEnum` (`TOTAL = 0`) in `POPULATION`, `axis.py`. 2. Its labels in `POPULATION_LABELS`, `utils/data_loader.py`, and its column in `step_04_population.py`. 3. The sums over `GENDER_AXIS` and `CITIZENSHIP_AXIS` in `submodels/vulnerability.py` and `submodels/mpi_levels.py`, which name the axes explicitly. 4. The columns and `axes` of the indicators measured on it. 5. Labels `ethical_select_{axis}` and `ethical_{axis}_{member}` in `i18n` |

Tests are in `tests/modules/ethics/` (`uv run pytest tests/modules/ethics`): cases and weights, data loading,
normalization, each sub-model, and the whole model on the real data.

Extraction steps and their outputs are described in
[pipeline_description.md](../../extraction/pipeline_description.md), data sources in
[input_data_documentation.md](../../extraction/input_data_documentation.md).

## 9. Reading results in code

```python
from bdt_mobility.model.axis import Citizenship, Gender
from bdt_mobility.modules.ethics.model import delta_mpi_map, fragility_levels, group_values

minors = m.ethical.expose.minors                             # intermediate results of the case
result = evaluate_model(m, None, extra_indexes=[minors.baseline_mpi, minors.fragility_thresholds])

delta = delta_mpi_map(result, m.ethical.outputs.delta_mpi["minors"], m.ethical.outputs.covered["minors"],
                      m.in_zones, gender=Gender.FEMALE, citizenship=Citizenship.STRANIERI)   # {zone: ΔMPI}

mpi = group_values(result, minors.baseline_mpi, gender=Gender.FEMALE)                        # one value per area
levels = fragility_levels(mpi, result.expected_value(minors.fragility_thresholds))           # 0-4
```

Axes left out are read at `TOTAL`. Always select by name: the order of the axes in the results is not the declared
one. The care time `effect` is one number for all areas and groups: read it with `result.expected_value`.

## 10. Known limits

- **Small overlaps are not monotonic.** Covering less than 10% of the care windows gives less stress than covering
  none: 5% gives 0.12, no overlap gives 0.2.
- **Elderly ignores the policy hours**: the overlap is constant, so ΔMPI depends only on behaviour and weights.
- **Elderly carers are as flexible as parents.** The project presentations describe them as less able to move their
  trips, but both care cases read the same behavioural parameters.
- **ΔMPI is never negative**: every effect is a burden, so the model cannot show a policy that makes life easier.
- **Perceived and structural indicators are on different scales**, roughly 2-40 against 100. At equal weight a
  perceived indicator counts less in the MPI, and ΔMPI comes only from perceived ones.
- **Survey answers are city-wide**: areas differ in ΔMPI only through vulnerability or the ticket burden.
- **Levels saturate by gender in the minors case**: with the 2023 data, 80 areas of 81 are Very High for women and 75
  are Very Low for men, so there the levels separate genders, not areas.
- **Simulated traffic is not used**: the model reads the policy and the behavioural parameters, not the trips
  that the transport model shifts or loses.
- **Scales use only the areas common to all the sources of a case**, so a source with fewer areas slightly moves them.

## Appendix A. Normalization in detail

**What this choice assumes**

| Assumption | Why | Implication |
| --- | --- | --- |
| Fragility is **relative to the city**, not to an absolute threshold | As in the city's study | The score says who is worse off *within Bologna*, never whether the city as a whole is doing well |
| The **observed extremes** measure how large a gap is | As in the city's study: it makes indicators with different units and spread comparable | Every indicator spreads over 100 points, however small its real range: 1 percentage point is worth 20 points for `perc_elderly_soc_service` (range 4–9%) and 3 for `soli_65` (6–38%) |
| **All groups share one scale** | Groups must be comparable with each other, not only areas: this is what makes structural differences between them visible | A woman's and a man's 120 mean the same thing. When groups are far apart they take up most of the range: for `single_parents_18y` the areas of the total group only go from 94 to 114 |
| **One year** sets the scale | `bil`, `minori1gen` and `peraffit` changed definition after 2021, so years should not be mixed without care | Scores of different years are not comparable (see below) |

**What the scale is sensitive to.** The scale is computed once, from the data the model is built with. Scenarios do
not move it; new data does. The dashboard's scenarios only change the policy and the behaviour, the first row below.

| What changes | The scale | Can results be compared with the baseline? |
| --- | --- | --- |
| **The policy** (hours, price) or the behaviour | Does not move, and neither do the structural scores | **Yes.** ΔMPI of different policies can be compared directly |
| **An indicator, overridden in a scenario** (from code only) | Stays that of the original data | **Yes for scores and MPI.** With 10% more elderly living alone in every area, the mean MPI goes from 51.1 to 52.2. Levels and ΔMPI need care, see below |
| **The data or the year** | Is computed again | **No.** The same 10% increase, loaded as new data, leaves every score as it was: average and range grow together. In the real data the average of `perfragsan` rises from 3.6% in 2022 to 5.9% in 2023, and scores 100 in both years |
| **One extreme area** | The range stretches or shrinks for everyone | **No**, if it comes with new data. Area 81 (170 residents) has the lowest `soli_65`, 5.9%. Without it the range would go from 32 to 23 percentage points, and all other areas would be 38% further from 100 |

When a scenario overrides a structural indicator, two later steps are still relative to the scenario itself:

- **Vulnerability** is divided by its mean in the scenario. If all areas get worse, the mean ΔMPI of elderly and minors
  does not change: only the differences between areas do.
- **Fragility levels** keep their centre, but σ is computed on the scenario, so the thresholds move slightly. To compare
  levels, use the thresholds of the baseline for both runs.

### Alternative techniques

| Technique | What changes from the default | Use it to | Sensitivity |
| --- | --- | --- | --- |
| `column_min_max` | Average and range are computed **for each group** | Rank the areas within one group | As the default, but each group depends on its own extremes. Average differences between groups disappear |
| `ratio` | 100 points are **the average itself**: 150 is one and a half times the average (for income, the average divided by the value) | Read scores as "times the average" | Extreme areas do not affect the others. Indicators with large relative gaps count more than their weight says |
| `ampi_range` | Average of 2023 and range of 2022-2023, **whatever the simulated year** | Compare years, as the city's study does | The simulated year does not move the scale: the 2022 average of `perfragsan` scores 86 instead of 100. New years must be added in the code, and all scores computed again |

For example, the area with the most lone fathers (`single_parents_18y`, 16.0%) scores 83 with the default, because
lone parents are mostly mothers. It scores 169 with `column_min_max`, because it is extreme among fathers.

The technique mostly affects the baseline MPI and the fragility levels. It reaches ΔMPI only through vulnerability, so
the ΔMPI of income does not depend on it. `ampi_range` also needs `history_years=AMPI_YEARS`, so that the levels use the
same years.
