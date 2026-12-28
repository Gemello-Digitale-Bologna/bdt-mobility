"""Scenarios: parameters, evaluation, the current scenario and the saved ones.

Behavior first (no rendering), then the sections, which render where they are called.
"""

from datetime import timedelta

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.data import get_adapter, guarded
from bdt_mobility.simulation.utils import to_number, to_time

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------

#: Widget key of the fragility-groups switch: a choice of the evaluation, not a model parameter.
GROUPS_PARAM = "fragility_groups"


def build_params(schema):
    """Group the schema parameters (labels in the current language) into slider specs.

    When the model has fragility groups, a first group without a name holds their switch.
    """
    groups = []
    if schema.fragility_groups:
        groups.append({"name": None, "params": [
            {'name': GROUPS_PARAM, 'label': t("params_fragility_groups"),
             'help': t("params_fragility_groups_help"), 'toggle': True,
             'time': False, 'distribution': False, 'value': True}]})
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


def flatten(params):
    return [p for g in params for p in g["params"]]


def restore_widget_state(all_params):
    # Streamlit drops the state of widgets not rendered in a run (comparison view,
    # st.rerun() on a language switch): restore the last evaluated values, not the defaults.
    for p in all_params:
        if p['name'] not in st.session_state:
            st.session_state[p['name']] = st.session_state.get(
                '__evaluated_params__', {}).get(p['name'], p['value'])


def get_params(all_params):
    return {p['name']: st.session_state[p['name']] for p in all_params}


def set_params(all_params, pvals):
    for p in all_params:  # parameters added to the schema since the save keep their default
        st.session_state[p['name']] = pvals.get(p['name'], p['value'])


def build_overrides(all_params, ui_values):
    """Slider values -> API overrides: seconds for times, [lo, hi] for distributions."""
    overrides = {}
    for p in all_params:
        if p.get('toggle'):
            continue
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

# ---------------------------------------------------------------------------
# Evaluation and session
# ---------------------------------------------------------------------------

def evaluate(all_params, ui_values):
    # No st.spinner: inside the layout it would push the content down and shift the
    # position of the charts after it, so that Streamlit redraws them from scratch.
    return guarded(get_adapter().run, build_overrides(all_params, ui_values),
                   ui_values.get(GROUPS_PARAM))


def init_session(all_params):
    if '__result__' not in st.session_state:
        ## Evaluate the defaults (first run only: nothing rendered yet to shift)
        with st.spinner(t("spinner_evaluating")):
            st.session_state['__result__'] = evaluate(all_params, get_params(all_params))
        st.session_state['__evaluated_params__'] = get_params(all_params)
        st.session_state['__saved_models__'] = {}
        st.session_state['__selected__'] = "Simulazione"
    if "__model_name__" not in st.session_state.keys():
        st.session_state["__model_name_key__"] = "scenario_example"
        st.session_state["__model_name__"] = t("scenario_example")
        st.session_state["__model_changed__"] = False
        save_model(st.session_state["__model_name__"],
                   st.session_state['__result__'],
                   st.session_state['__evaluated_params__'])


def current_result(all_params, header):
    """Result of the sliders' values, evaluated when they changed; ``header`` is the placeholder
    of :func:`scenario_header`, marked modified on a new evaluation."""
    current_params = get_params(all_params)
    if current_params != st.session_state['__evaluated_params__']:
        st.session_state['__result__'] = evaluate(all_params, current_params)
        st.session_state['__evaluated_params__'] = current_params
        st.session_state['__model_changed__'] = True
        header.header(t("scenario_header_modified").format(get_model_name()))
    return st.session_state['__result__']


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

# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------

def scenario_header():
    """Header with the scenario name; returns its placeholder (see :func:`current_result`)."""
    placeholder = st.empty()
    if st.session_state['__model_changed__']:
        placeholder.header(t("scenario_header_modified").format(get_model_name()))
    else:
        placeholder.header(t("scenario_header").format(get_model_name()))
    return placeholder


def params_panel(params):
    st.header(t("header_parameters"))
    for g in params:
        if g["name"] is None:  # switches: always visible, above the sliders
            for p in g["params"]:
                st.toggle(p['label'], key=p['name'], help=p['help'])
            continue
        with st.expander(f'**{g["name"]}**', False):
            for p in g["params"]:
                time_format = 'HH:mm' if p['time'] else None
                st.slider(p['label'], min_value=p['min'], max_value=p['max'], step=p['step'],
                          format=time_format, key=p['name'])


def scenario_picker(title):
    """Current or saved scenario; returns its result."""
    st.subheader(title)
    name = st.selectbox(title,
                        [t("scenario_current")] + get_saved_models_list(),
                        label_visibility="collapsed")
    if name == t("scenario_current"):
        return st.session_state['__result__']
    result, _ = get_saved_model(name)
    return result


def _save_body():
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


def save_dialog():
    # Built when opened, so the title follows the language.
    st.dialog(t("dialog_save_title"))(_save_body)()


def _load_body(all_params):
    st.markdown(t("dialog_load_warning"))
    name = st.selectbox(t("dialog_load_name"),
                        get_saved_models_list(),
                        placeholder=t("dialog_load_placeholder"),
                        )
    if st.button(t("btn_confirm"), key="confirm-get-saves-model"):
        if name is not None:
            st.session_state['__result__'], pvals = get_saved_model(name)
            set_params(all_params, pvals)
            st.session_state['__evaluated_params__'] = dict(pvals)
            st.session_state['__model_name__'] = name
            st.session_state.pop('__model_name_key__', None)
            st.session_state['__model_changed__'] = False
        st.rerun()


def load_dialog(all_params):
    st.dialog(t("dialog_load_title"))(_load_body)(all_params)
