if __name__ == "__main__":
    import streamlit.runtime
    if not streamlit.runtime.exists():
        import subprocess
        import sys
        sys.exit(subprocess.call(["streamlit", "run", __file__, *sys.argv[1:]]))


# Streamlit dashboard of the mobility model.
#
# Runs in-process by default; with BDT_MOBILITY_API_URL set it drives the model
# through the REST API instead (bdt_mobility.simulation.api), without importing
# the model at all. See docs/simulation/architecture.md.
# (A comment, not a string: Streamlit "magic" would render a bare string literal.)

import logging
import os
from contextlib import contextmanager
from datetime import timedelta
from functools import partial
import streamlit as st
import streamlit.components.v1 as components

from bdt_mobility.simulation.adapter import AdapterError, InvalidParameters, MobilityAdapter
from bdt_mobility.simulation.backend.output import ethics_group
from bdt_mobility.simulation.utils import to_number, to_time
from bdt_mobility.simulation.view import plot_flow, plot_traffic, plot_emissions, set_map
from bdt_mobility.simulation.plot import plot_ethics_map
from bdt_mobility.simulation.session_lang import t, get_lang

import pandas as pd

API_URL = os.environ.get("BDT_MOBILITY_API_URL")
MODEL_KEY = os.environ.get("BDT_MOBILITY_MODEL_KEY", "bologna")


st.set_page_config(
    page_title=t("dashboard_title"),
    layout="wide",
    initial_sidebar_state="collapsed"
)


@st.cache_resource(show_spinner=t("spinner_loading_model"))
def get_adapter() -> MobilityAdapter:
    """One adapter per process: over HTTP if ``BDT_MOBILITY_API_URL`` is set, else in-process."""
    if API_URL:
        from bdt_mobility.simulation.http_adapter import HttpAdapter
        return HttpAdapter(API_URL, MODEL_KEY)
    from bdt_mobility.simulation.local_adapter import LocalAdapter
    return LocalAdapter()


def guarded(fn, *args):
    """Call the model; on failure show a message (not a traceback) and stop this run.

    The next user interaction retries.
    """
    try:
        return fn(*args)
    except InvalidParameters as e:
        st.error(t("error_invalid_parameters").format(e))
    except AdapterError as e:
        logging.getLogger(__name__).warning("%s", e)
        st.error(t("error_service"))
    st.stop()


@st.cache_data(ttl=300, show_spinner=False)
def get_schema(lang):
    """Parameter schema, refreshed every 5 minutes (the API may restart with a new config)."""
    return get_adapter().schema(lang)


adapter = get_adapter()
schema = guarded(get_schema, get_lang())

aree_gdf_inside = guarded(adapter.zones)
in_zones = aree_gdf_inside["index"].to_numpy()
zones_to_names = dict(zip(aree_gdf_inside["index"], aree_gdf_inside["name"]))
names_in_to_zones = {name: z for z, name in zones_to_names.items()}
set_map(aree_gdf_inside)


def _build_params():
    """Group the schema parameters (labels in the current language) into slider specs."""
    groups = []
    for spec in schema.parameters:
        if spec.is_time:
            p = {'name': spec.name, 'label': spec.label, 'time': True, 'distribution': False,
                 'value': to_time(spec.default),
                 'min': to_time(spec.min_value), 'max': to_time(spec.max_value),
                 'step': timedelta(seconds=spec.step)}
        else:
            p = {'name': spec.name, 'label': spec.label, 'time': False,
                 'distribution': spec.is_distribution,
                 'value': spec.default_range if spec.is_distribution else spec.default,
                 'min': spec.min_value, 'max': spec.max_value, 'step': spec.step}
        if not groups or groups[-1]["name"] != spec.group:
            groups.append({"name": spec.group, "params": []})
        groups[-1]["params"].append(p)
    return groups

params = _build_params()

all_params = [p for g in params for p in g["params"]]

# Streamlit drops the state of widgets not rendered in a run (comparison view,
# st.rerun() on a language switch): restore the last evaluated values, not the defaults.
for p in all_params:
    if p['name'] not in st.session_state:
        st.session_state[p['name']] = st.session_state.get(
            '__evaluated_params__', {}).get(p['name'], p['value'])


def get_params():
    return {p['name']: st.session_state[p['name']] for p in all_params}


def build_overrides(ui_values):
    """Slider values -> API overrides: seconds for times, [lo, hi] for distributions."""
    overrides = {}
    for p in all_params:
        value = ui_values[p['name']]
        if p['distribution']:
            lo, hi = value
            if p['time']:
                lo, hi = to_number(lo), to_number(hi)
            overrides[p['name']] = [float(lo), float(hi)]
        elif p['time']:
            overrides[p['name']] = to_number(value)
        else:
            overrides[p['name']] = float(value)
    return overrides


def evaluate(ui_values):
    # No st.spinner: inside the layout it would push the content down and shift the
    # position of the charts after it, so that Streamlit redraws them from scratch.
    return guarded(adapter.run, build_overrides(ui_values))


if '__result__' not in st.session_state:
    ## Evaluate the defaults (first run only: nothing rendered yet to shift)
    with st.spinner(t("spinner_evaluating")):
        st.session_state['__result__'] = evaluate(get_params())
    st.session_state['__evaluated_params__'] = get_params()
    st.session_state['__saved_models__'] = {}
    st.session_state['__selected__'] = "Simulazione"

############################## DOWNLOAD ##############################

time_index = [f"{h:02d}:{m:02d}" for h in range(24) for m in range(0, 60, 5)]

def prepare_dataframe(result, metric, include_ref, include_mod, include_zones):
    series = result.series[metric]
    df = pd.DataFrame(index=pd.Index(time_index, name=t("plot_time")))
    if include_ref:
        df["TOTALE (rif)"] = series.base
        if include_zones:
            for z in in_zones:
                df[f"{zones_to_names[z]} (rif)"] = series.base_zone[z]
    if include_mod:
        df["TOTALE (mod)"] = series.modified
        if include_zones:
            for z in in_zones:
                df[f"{zones_to_names[z]} (mod)"] = series.modified_zone[z]
    return df

@st.dialog(t("dialog_download_title"))
def download(name, file_name, df_function):
    def download_js(df):
        return """
            <button type="button" id="picker">Download</button>
            <script>
                async function run() {
                    const handle = await showSaveFilePicker({
                        suggestedName: '%s',
                        types: [{
                            description: 'CSV Data',
                            accept: {'text/plain': ['.csv']},
                        }],
                    });
                    const blob = new Blob([`%s`]);
                    const writableStream = await handle.createWritable();
                    await writableStream.write(blob);
                    await writableStream.close();
                    parent.document.querySelector('[aria-label="Close"]').click()
                }
                document.getElementById("picker").onclick = run
            </script>
            """ % (file_name, df.to_csv())

    st.write(t("dialog_download_progress").format(name))
    include_reference = st.checkbox(t("dialog_download_include_ref"), value=True)
    include_modified = st.checkbox(t("dialog_download_include_mod"), value=True)
    include_zones = st.checkbox(t("dialog_download_include_zones"), value=False)
    df = df_function(include_reference, include_modified, include_zones)
    components.html(download_js(df), height=30)

################################# SAVE AND GET MODELS

def save_model(name, result, params):
    st.session_state['__saved_models__'][name] = ( result, params )

def get_saved_model(name):
    return st.session_state['__saved_models__'][name]

def get_saved_models_list():
    return list(st.session_state['__saved_models__'].keys())

def get_model_name():
    if st.session_state.get("__model_name_key__"):
        return t(st.session_state["__model_name_key__"])
    return st.session_state["__model_name__"]

def set_params(pvals):
    for p in all_params:  # parameters added to the schema since the save keep their default
        st.session_state[p['name']] = pvals.get(p['name'], p['value'])

@st.dialog(t("dialog_save_title"))
def save_model_dialog():
    name = st.text_input(t("dialog_save_name"))
    existing = name in get_saved_models_list()
    if st.button(t("btn_confirm"), key="confirm-save-model"):
        if name == "":
            st.toast(t("dialog_save_error_empty"))
        elif name == t("scenario_current"):
            st.toast(t("dialog_save_error_reserved"))
        elif existing:
            st.toast(t("dialog_save_error_exists"))
        else:
            save_model(name,
                       st.session_state['__result__'],
                       st.session_state['__evaluated_params__'],
                       )
            st.session_state['__model_name__'] = name
            st.session_state.pop('__model_name_key__', None)
            st.session_state['__model_changed__'] = False
            st.rerun()

@st.dialog(t("dialog_load_title"))
def get_saved_model_dialog():
    st.markdown(t("dialog_load_warning"))
    name = st.selectbox(t("dialog_load_name"),
                        get_saved_models_list(),
                        placeholder=t("dialog_load_placeholder"),
                        )
    if st.button(t("btn_confirm"), key="confirm-get-saves-model"):
        if name is not None:
            st.session_state['__result__'], pvals = get_saved_model(name)
            set_params(pvals)
            st.session_state['__evaluated_params__'] = dict(pvals)
            st.session_state['__model_name__'] = name
            st.session_state.pop('__model_name_key__', None)
            st.session_state['__model_changed__'] = False
        st.rerun()

if "__model_name__" not in st.session_state.keys():
    st.session_state["__model_name_key__"] = "scenario_example"
    st.session_state["__model_name__"] = t("scenario_example")
    st.session_state["__model_changed__"] = False
    save_model(st.session_state["__model_name__"],
               st.session_state['__result__'],
               st.session_state['__evaluated_params__'])


################################## KPIS

def display_kpis(result):
    kpis = result.kpis
    for c in schema.kpi_groups:
        st.markdown(f'**{c["label"]}**')
        for p, l in c['kpis'].items():
            if p in kpis.keys():
                st.write(f'- {l}: {kpis[p]:_}'.replace('_', '$\\,$'))


#################################################################################
#####################          STREAMLIT APP              #######################
#################################################################################
st.markdown(
    """
    <style>
        div.block-container{padding-top:1.5rem;}
        [data-testid="stSidebar"]{
            visibility: hidden;
        }
        div.st-key-custom_viz_setup_expander [data-testid=stExpander] details summary {
            background-color: rgb(255, 75, 75);
            color: white;
        }
        div.st-key-custom_viz_setup_expander [data-testid=stExpander] details summary p{
            font-size: 1rem;
        }
        div.st-key-custom_kpis_expander [data-testid=stExpander] details summary p{
            font-size: 28px;
            font-weight: 600;
        }
    </style>
    """,
    unsafe_allow_html=True
)

HORIZONTAL_STYLE = """
<style class="hide-element">
    /* Hides the style container and removes the extra spacing */
    .element-container:has(.hide-element) {
        display: none;
    }
    /*
        The selector for >.element-container is necessary to avoid selecting the whole
        body of the streamlit app, which is also a stVerticalBlock.
    */
    div[data-testid="stVerticalBlock"]:has(> .element-container .horizontal-marker) {
        display: flex;
        flex-direction: row !important;
        flex-wrap: wrap;
        gap: 0.5rem;
        align-items: baseline;
    }
    /* Buttons and their parent container all have a width of 704px, which we need to override */
    div[data-testid="stVerticalBlock"]:has(> .element-container .horizontal-marker) div {
        width: max-content !important;
    }
    /* Just an example of how you would style buttons, if desired */
    /*
    div[data-testid="stVerticalBlock"]:has(> .element-container .horizontal-marker) button {
        border-color: red;
    }
    */
</style>
"""

@contextmanager
def st_horizontal():
    st.markdown(HORIZONTAL_STYLE, unsafe_allow_html=True)
    with st.container():
        st.markdown('<span class="hide-element horizontal-marker"></span>', unsafe_allow_html=True)
        yield
################################# TITLE

st.title(t("dashboard_title"))

# Language selector - placed below title to avoid overlap with Streamlit header
col_title, col_lang = st.columns([6, 1])
with col_lang:
    lang_options = {"Italiano": "it", "English": "en"}
    current_lang = get_lang()
    current_label = [k for k, v in lang_options.items() if v == current_lang][0]
    selected_label = st.selectbox("Language", list(lang_options.keys()),
                                  index=list(lang_options.keys()).index(current_label))
    selected_lang = lang_options[selected_label]
    if selected_lang != current_lang:
        st.session_state["__lang__"] = selected_lang
        st.rerun()

################################# VISUALIZATION PARAMETERS

ZONE = 0
ZONE_NAME = ""
TIME = (to_time(0), to_time(3600 * 24))

c_buttons, c_viz = st.columns([3, 0.75])
with c_viz:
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
                        ZONE = in_zones
                        ZONE_NAME = sorted(names_in_to_zones)
                    elif type(zone) is list:
                        ZONE = [names_in_to_zones[z] for z in zone]
                        ZONE_NAME = zone
                    else:
                        ZONE = [names_in_to_zones[zone]]
                        ZONE_NAME = [zone]
                case view if view == t("viz_map"):
                    ZONE = -1
                    TIME = time
                case _:
                    ZONE = 0

with c_buttons:
    if st.session_state['__selected__'] == "Comparazione":
        if st.button(t("btn_back"), type="primary"):
            st.session_state['__selected__'] = "Simulazione"
            st.rerun()
    else:  # "Simulazione"
        with st_horizontal():
            if st.button(t("btn_save"), type="primary"):
                save_model_dialog()
            if st.button(t("btn_load"), type="primary"):
                get_saved_model_dialog()
            if st.button(t("btn_compare"), type="primary"):
                st.session_state['__selected__'] = "Comparazione"
                st.rerun()

if st.session_state['__selected__'] == "Comparazione":
    c1, c2 = st.columns(2)
    with c1:
        st.subheader(t("scenario_a"))
        s1 = st.selectbox(t("scenario_a"),
                          [t("scenario_current")] + get_saved_models_list(),
                          label_visibility="collapsed")
        if s1 == t("scenario_current"):
            result1 = st.session_state['__result__']
        else:
            result1, _ = get_saved_model(s1)
    with c2:
        st.subheader(t("scenario_b"))
        s2 = st.selectbox(t("scenario_b"),
                          [t("scenario_current")] + get_saved_models_list(),
                          label_visibility="collapsed")
        if s2 == t("scenario_current"):
            result2 = st.session_state['__result__']
        else:
            result2, _ = get_saved_model(s2)
    with st.container(key="custom_kpis_expander"):
        with st.expander(t("header_indicators")):
            c1, c2 = st.columns(2)
            with c1:
                display_kpis(result1)
            with c2:
                display_kpis(result2)
    st.subheader(t("header_inflow"))
    c1, c2 = st.columns(2)
    with c1:
        fig = plot_flow(result1, ZONE, TIME)
        st.plotly_chart(fig, width='content', key="flow_left")
    with (c2):
        fig = plot_flow(result2, ZONE, TIME)
        st.plotly_chart(fig, width='content', key="flow_right")
    st.subheader(t("header_traffic"))
    c1, c2 = st.columns(2)
    with c1:
        fig = plot_traffic(result1, ZONE, TIME)
        st.plotly_chart(fig, width='content', key="traffic_left")
    with (c2):
        fig = plot_traffic(result2, ZONE, TIME)
        st.plotly_chart(fig, width='content', key="traffic_right")
    st.subheader(t("header_emissions"))
    c1, c2 = st.columns(2)
    with c1:
        fig = plot_emissions(result1, ZONE, TIME)
        st.plotly_chart(fig, width='content', key="emissions_left")
    with (c2):
        fig = plot_emissions(result2, ZONE, TIME)
        st.plotly_chart(fig, width='content', key="emissions_right")

if st.session_state['__selected__'] == "Simulazione":

    model_name_placeholder = st.empty()
    if st.session_state['__model_changed__']:
        model_name_placeholder.header(t("scenario_header_modified").format(get_model_name()))
    else:
        model_name_placeholder.header(t("scenario_header").format(get_model_name()))

    # Create a row layout
    c_kpis, c_plot, c_form = st.columns([1, 2, 0.75])

    # Parameters
    with c_form:
        c_form.header(t("header_parameters"))
        for g in params:
            with st.expander(f'**{g["name"]}**', False):
                for p in g["params"]:
                    time_format = 'HH:mm' if p['time'] else None
                    st.slider(p['label'], min_value=p['min'], max_value=p['max'], step=p['step'],
                              format=time_format, key=p['name'])


    with (c_plot):
        current_params = get_params()
        if current_params != st.session_state['__evaluated_params__']:
            st.session_state['__result__'] = evaluate(current_params)
            st.session_state['__evaluated_params__'] = current_params
            st.session_state['__model_changed__'] = True
            model_name_placeholder.header(t("scenario_header_modified").format(get_model_name()))

        result = st.session_state['__result__']

        c1, c2 = st.columns([3,1])
        with c1:
            st.subheader(t("header_inflow"))
        with c2:
            download_button = st.button(t("btn_download"), type="primary", key="download_inflow")
            if download_button:
                download(t("header_inflow"), "inflow.csv",
                         partial(prepare_dataframe, result, "inflow"))

        fig = plot_flow(result, ZONE, TIME)
        st.plotly_chart(fig, width='content')

        c1, c2 = st.columns([3,1])
        with c1:
            st.subheader(t("header_traffic"))
        with c2:
            download_button = st.button(t("btn_download"), type="primary", key="download_traffic")
            if download_button:
                download(t("header_traffic"), "traffic.csv",
                         partial(prepare_dataframe, result, "traffic"))
        fig = plot_traffic(result, ZONE, TIME)
        st.plotly_chart(fig, width='content')

        c1, c2 = st.columns([3,1])
        with c1:
            st.subheader(t("header_emissions"))
        with c2:
            download_button = st.button(t("btn_download"), type="primary", key="download_emissions")
            if download_button:
                download(t("header_emissions"), "emissions.csv",
                         partial(prepare_dataframe, result, "emissions"))
        fig = plot_emissions(result, ZONE, TIME)
        st.plotly_chart(fig, width='content')

#################### ETHICAL VISUALISATION #############################

        if schema.ethics_enabled and result.ethics is not None:
            # selection to navigate the cases
            ETHICAL_CASE_LABELS = {case: t(f"ethical_case_{case}") for case in schema.ethical_cases}
            # One selector per axis; "total" is the whole population.
            ETHICAL_AXIS_LABELS = {
                axis: {g: t(f"ethical_{axis}_{g}") for g in groups}
                for axis, groups in schema.ethical_axes.items()
            }
            ethical_columns = st.columns(1 + len(ETHICAL_AXIS_LABELS))
            with ethical_columns[0]:
                ethical_case = st.selectbox(
                    t("ethical_select_case"),
                    list(ETHICAL_CASE_LABELS.keys()),
                    format_func=lambda k: ETHICAL_CASE_LABELS[k],
                )
            ethical_selection = {}
            for column, (axis, labels) in zip(ethical_columns[1:], ETHICAL_AXIS_LABELS.items()):
                with column:
                    ethical_selection[axis] = st.selectbox(
                        t(f"ethical_select_{axis}"),
                        list(labels.keys()),
                        format_func=lambda k, labels=labels: labels[k],
                    )

            # Axes the case does not carry show the total.
            ethical_groups = {
                axis: group if axis in schema.ethical_cases[ethical_case] else "total"
                for axis, group in ethical_selection.items()
            }
            delta_map = result.ethics[ethical_case][ethics_group(*ethical_groups.values())]

            # plot the delta map
            st.subheader(t("ethical_delta_mpi_header").format(
                case=ETHICAL_CASE_LABELS[ethical_case],
                slice=" / ".join(ETHICAL_AXIS_LABELS[a][g] for a, g in ethical_groups.items()),
                year=schema.ethical_year,
            ))
            fig = plot_ethics_map(
                delta_map.values,
                label=t("ethical_delta_mpi_label").format(case=ETHICAL_CASE_LABELS[ethical_case]),
                column=delta_map.column,
                year=schema.ethical_year,
            )
            st.plotly_chart(fig, width='content')


    with c_kpis:
        st.subheader(t("header_indicators"))
        display_kpis(result)
