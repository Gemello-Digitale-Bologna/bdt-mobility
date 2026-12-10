"""Comparison: a scenario against a reference, on the indicators of the overview, then chart by
chart.

The indicators are the values of each scenario with its policy and the change from the reference
to the scenario (the overview shows the change of one scenario from the one without the
policy). The charts are those
pinned from the focus pages, each with the parameters of the view it was pinned from.
"""

import pandas as pd
import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import controls
from bdt_mobility.simulation.ui.modules import CHARTS
from bdt_mobility.simulation.ui.modules.ethics.indicators import case_indicators, level_changes
from bdt_mobility.simulation.ui.modules.transport.indicators import emission_effects, peak
from bdt_mobility.simulation.ui.state import pins
from bdt_mobility.simulation.ui.utils.format import fmt
from bdt_mobility.simulation.ui.utils.timesteps import step_time
from bdt_mobility.simulation.ui.widgets import title_with_actions


def side_by_side(ctx, results, chart_id, params, key):
    """The chart ``chart_id`` of :data:`CHARTS` with ``params``, one column per scenario."""
    for column, result, side in zip(st.columns(len(results)), results, ("a", "b")):
        with column:
            CHARTS[chart_id].draw(ctx, result, params, key=f"{key}_{side}")


def pinned_charts(ctx, results):
    """The pinned charts, each with its unpin button; a button unpins them all."""
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(t("comparison_pinned").format(n=len(pins.pins())))
        st.button(t("comparison_unpin_all"), key="unpin_all", icon=":material/keep_off:",
                  on_click=pins.clear)
    for pin in list(pins.pins()):
        chart, params = CHARTS[pin["chart"]], pin["params"]
        with title_with_actions(chart.title(ctx, params), f"pinned_{pin['id']}"):
            st.button(t("btn_unpin"), key=f"unpin_{pin['id']}", icon=":material/keep_off:",
                      on_click=pins.unpin, args=(pin["id"],))
        side_by_side(ctx, results, pin["chart"], params, key=f"pinned_{pin['id']}")


#: Colour of a change for the better (1) and for the worse (-1).
_TONES = {1: "color: #21c354", -1: "color: #ff4b4b", 0: ""}


def _change(a, b, unit, decimals, better, percent=True):
    """``(text, tone)`` of the change from ``a`` to ``b``: in percent (if ``percent``) and in
    ``unit`` (if not ``None``); ``better``: 1 if a higher value is better, -1 if a lower one."""
    d = round(b - a, decimals)
    if d == 0:
        return t("comparison_unchanged"), 0
    parts = ([f"{fmt(100 * (b - a) / a, 1, sign=True)}%"] if percent and a else []) + (
        [f"{fmt(d, decimals, sign=True)} {unit}"] if unit is not None else [])
    text = f"{parts[0]} ({parts[1]})" if len(parts) == 2 else parts[0]
    return text, better if d > 0 else -better


def indicator_rows(ctx, a, b):
    """``(dimension, indicator, value in A, value in B, change from A to B, tone)`` for the
    indicators of the overview, each scenario with its policy; tone: 1 for the better, -1 for
    the worse, 0 unchanged."""
    day, kg = t("overview_unit_vehicles_day"), t("overview_unit_kg_day")
    rows = []
    for dimension, label, kpi, unit, scale, decimals, better in (
            ("transport", "overview_inflow", "Modified inflow [veh/day]", day, 1, 0, -1),
            ("transport", "overview_traffic", "Modified traffic [max veh]",
             t("overview_unit_vehicles"), 1, 0, -1),
            ("transport", "overview_mode_shift", "Mode-shifted inflow [veh/day]", day, 1, 0, 1),
            ("emissions", "overview_nox_day", "Emissions [NOx gr/day]", kg, 1000, 1, -1)):
        va, vb = a.kpis[kpi] / scale, b.kpis[kpi] / scale
        rows.append((dimension, t(label), f"{fmt(va, decimals)} {unit}",
                     f"{fmt(vb, decimals)} {unit}", *_change(va, vb, unit, decimals, better)))

    pa, pb = peak(a.series["emissions"]), peak(b.series["emissions"])
    rows.append(("emissions", t("overview_nox_peak"),
                 t("comparison_at").format(time=step_time(pa["after_step"])),
                 t("comparison_at").format(time=step_time(pb["after_step"])),
                 *_change(pa["after"], pb["after"], None, 1, -1)))
    fa, fb = (emission_effects(r.series["traffic"], r.series["emissions"])["fleet"] / 1000
              for r in (a, b))
    rows.append(("emissions", t("overview_fleet"), f"{fmt(fa, 1, sign=True)} {kg}",
                 f"{fmt(fb, 1, sign=True)} {kg}", *_change(fa, fb, kg, 1, -1, percent=False)))

    if ctx.schema.ethics_enabled and a.ethics_data and b.ethics_data:
        for case in ctx.schema.ethical_cases:
            da, db = a.ethics_data[case], b.ethics_data[case]
            ha, hb = case_indicators(da)["high"][1], case_indicators(db)["high"][1]
            up, down = level_changes(da, db)
            net, moved = hb - ha, up - down
            tone = -1 if (net or moved) > 0 else 1 if (net or moved) < 0 else 0
            text = (t("comparison_unchanged") if not (net or up or down) else
                    t("comparison_levels").format(net=f"{net:+d}" if net else "0",
                                                  up=up, down=down))
            rows.append(("ethics", t(f"ethical_case_{case}"), t("comparison_high").format(n=ha),
                         t("comparison_high").format(n=hb), text, tone))
    return rows


def indicators(ctx, a, b):
    """The table of :func:`indicator_rows`; ``a`` and ``b``: ``(name, result)`` of the
    reference and of the scenario. The changes are green for the better, red for the worse."""
    (name_a, a), (name_b, b) = a, b
    if name_a == name_b:
        name_a, name_b = f"{name_a} · {t('scenario_a')}", f"{name_b} · {t('scenario_b')}"
    rows = indicator_rows(ctx, a, b)
    columns = [t("comparison_dimension"), t("header_indicators"), name_a, name_b,
               t("comparison_change")]
    table = pd.DataFrame([r[:5] for r in rows], columns=columns)
    table[columns[0]] = [t(f"overview_{d}") for d in table[columns[0]]]
    tones = [_TONES[r[5]] for r in rows]
    st.dataframe(table.style.apply(lambda _: tones, subset=[columns[-1]]), hide_index=True)
    st.caption(t("comparison_indicators_caption"))


def render(ctx):
    st.header(t("nav_comparison"))
    c1, c2 = st.columns(2)
    with c1:
        a = controls.scenario_picker(t("scenario_a"), "reference")
    with c2:
        b = controls.scenario_picker(t("scenario_b"), "scenario")
    indicators(ctx, a, b)
    if pins.pins():
        pinned_charts(ctx, (a[1], b[1]))
    else:
        st.info(t("comparison_no_pins"), icon=":material/keep:")
