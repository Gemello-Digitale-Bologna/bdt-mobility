"""Scenarios: the parameters of the sliders, the evaluation, the active scenario and the saved
ones. Drawn by :mod:`~bdt_mobility.simulation.ui.controls`."""

from datetime import timedelta

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui.data import get_adapter, guarded
from bdt_mobility.simulation.ui.utils.timesteps import to_number, to_time

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------

def build_params(schema):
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


def flatten(params):
    return [p for g in params for p in g["params"]]


def restore_widget_state(all_params):
    # Streamlit drops the state of widgets not rendered in a run (any page but the scenario
    # editor): restore the values of the last run, so that changes not simulated yet survive a
    # visit to another page. Values still there are written back too: a slider whose label
    # changes (language) is a new widget, which starts from this value.
    last = st.session_state.get('__slider_values__', {})
    for p in all_params:
        st.session_state[p['name']] = st.session_state.get(
            p['name'], last.get(p['name'], p['value']))
    st.session_state['__slider_values__'] = get_params(all_params)


def get_params(all_params):
    return {p['name']: st.session_state[p['name']] for p in all_params}


def set_params(all_params, pvals):
    for p in all_params:  # parameters added to the schema since the save keep their default
        st.session_state[p['name']] = pvals.get(p['name'], p['value'])


def build_overrides(all_params, ui_values):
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

# ---------------------------------------------------------------------------
# Evaluation and session
# ---------------------------------------------------------------------------

def evaluate(all_params, ui_values):
    # No st.spinner: inside the layout it would push the content down and shift the
    # position of the charts after it, so that Streamlit redraws them from scratch.
    return guarded(get_adapter().run, build_overrides(all_params, ui_values))


def init_session(all_params):
    if '__result__' not in st.session_state:
        ## Evaluate the defaults (first run only: nothing rendered yet to shift)
        with st.spinner(t("spinner_evaluating")):
            st.session_state['__result__'] = evaluate(all_params, get_params(all_params))
        st.session_state['__evaluated_params__'] = get_params(all_params)
        st.session_state['__saved_models__'] = {}
    if "__model_name__" not in st.session_state.keys():
        st.session_state["__model_name__"] = t("scenario_example")
        st.session_state["__model_changed__"] = False
        save_model(st.session_state["__model_name__"],
                   st.session_state['__result__'],
                   st.session_state['__evaluated_params__'])


def pending(all_params):
    """Whether the sliders differ from the parameters of the active scenario."""
    return get_params(all_params) != st.session_state['__evaluated_params__']


def simulate(all_params):
    """Evaluate the sliders' values: the result becomes the active scenario of every page."""
    params = get_params(all_params)
    st.session_state['__result__'] = evaluate(all_params, params)
    st.session_state['__evaluated_params__'] = params
    st.session_state['__model_changed__'] = True


def active_result():
    """Result of the active scenario, read by every view."""
    return st.session_state['__result__']


def save_model(name, result, params):
    st.session_state['__saved_models__'][name] = ( result, params )

def get_saved_model(name):
    return st.session_state['__saved_models__'][name]

def get_saved_models_list():
    return list(st.session_state['__saved_models__'].keys())


def load(all_params, name):
    """Make the saved scenario *name* the active one, sliders included, without evaluating."""
    st.session_state['__result__'], pvals = get_saved_model(name)
    set_params(all_params, pvals)
    st.session_state['__evaluated_params__'] = dict(pvals)
    st.session_state['__model_name__'] = name
    st.session_state['__model_changed__'] = False


def save_active(name):
    """Save the active scenario as ``name``, which becomes its name."""
    save_model(name, st.session_state['__result__'], st.session_state['__evaluated_params__'])
    st.session_state['__model_name__'] = name
    st.session_state['__model_changed__'] = False


def active_name():
    """Name of the active scenario: ``None`` if it is new, not saved."""
    if st.session_state['__model_changed__']:
        return None
    return st.session_state['__model_name__']
