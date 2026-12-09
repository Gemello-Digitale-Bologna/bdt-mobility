"""Transport: KPIs, visualization settings and the CSV of the inflow/traffic/emissions series."""

from datetime import timedelta

import pandas as pd
import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.utils import to_time

time_index = [f"{h:02d}:{m:02d}" for h in range(24) for m in range(0, 60, 5)]


def prepare_dataframe(ctx, result, metric, include_ref, include_mod, include_zones):
    series = result.series[metric]
    df = pd.DataFrame(index=pd.Index(time_index, name=t("plot_time")))
    if include_ref:
        df["TOTALE (rif)"] = series.base
        if include_zones:
            for z in ctx.in_zones:
                df[f"{ctx.zones_to_names[z]} (rif)"] = series.base_zone[z]
    if include_mod:
        df["TOTALE (mod)"] = series.modified
        if include_zones:
            for z in ctx.in_zones:
                df[f"{ctx.zones_to_names[z]} (mod)"] = series.modified_zone[z]
    return df


def kpi_list(schema, result):
    kpis = result.kpis
    for c in schema.kpi_groups:
        st.markdown(f'**{c["label"]}**')
        for p, l in c['kpis'].items():
            if p in kpis.keys():
                st.write(f'- {l}: {kpis[p]:_}'.replace('_', '$\\,$'))


def viz_settings(ctx):
    """Settings expander; returns the zone argument of the plots (0 whole area, -1 map, else
    zone ids) and the time window."""
    ZONE = 0
    TIME = (to_time(0), to_time(3600 * 24))
    names_in_to_zones = ctx.names_in_to_zones
    with st.container(key="custom_viz_setup_expander"):
        with st.expander(t("viz_settings"), False):
            viewtype = st.selectbox(t("viz_type"), [t("viz_full_area"), t("viz_zone_selection"), t("viz_map")])
            if viewtype == t("viz_zone_selection"):
                multi_zone = st.checkbox(t("viz_multi_zone"))
                if multi_zone:
                    zone = st.multiselect(t("viz_zones"), sorted(names_in_to_zones), placeholder=t("viz_zones_placeholder"))
                else:
                    zone = st.selectbox(t("viz_zone"), sorted(names_in_to_zones))
            if viewtype == t("viz_map"):
                time_interval = st.checkbox(t("viz_time_interval"))
                if time_interval:
                    time = st.slider(t("viz_time"), value=TIME,
                                     min_value=to_time(0), max_value=to_time(3600 * 24), step=timedelta(seconds=900),
                                     format="HH:mm")
                else:
                    time = st.slider(t("viz_time"), value=to_time(3600 * 6),
                                     min_value=to_time(0), max_value=to_time(3600 * 24), step=timedelta(seconds=900),
                                     format="HH:mm")
            match viewtype:
                case view if view == t("viz_full_area"):
                    ZONE = 0
                case view if view == t("viz_zone_selection"):
                    if not zone:
                        ZONE = ctx.in_zones
                    elif type(zone) is list:
                        ZONE = [names_in_to_zones[z] for z in zone]
                    else:
                        ZONE = [names_in_to_zones[zone]]
                case view if view == t("viz_map"):
                    ZONE = -1
                    TIME = time
                case _:
                    ZONE = 0
    return ZONE, TIME
