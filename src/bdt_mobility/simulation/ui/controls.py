"""Widgets acting on the scenarios of the session (:mod:`.state.scenarios`): the sliders of the
parameters, the active scenario in the sidebar, the save and load dialogs, the scenarios picked
for the comparison."""

import streamlit as st

from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.state import scenarios
from bdt_mobility.simulation.ui.state.views import view_key


def params_panel(params):
    st.subheader(t("header_parameters"))
    for g in params:
        with st.expander(f'**{g["name"]}**', False):
            for p in g["params"]:
                time_format = 'HH:mm' if p['time'] else None
                st.slider(p['label'], min_value=p['min'], max_value=p['max'], step=p['step'],
                          format=time_format, key=p['name'])


#: The current scenario among the saved ones of :func:`scenario_picker`.
CURRENT = "__current__"


def scenario_picker(title, name):
    """Current or saved scenario, picked under ``title`` (kept as ``name`` of the comparison);
    returns its ``(name, result)``, the current one named as the active scenario
    (:data:`scenario_new` if not saved)."""
    st.subheader(title)
    labels = {CURRENT: t("scenario_current")} | {n: n for n in scenarios.get_saved_models_list()}
    picked = st.selectbox(title, list(labels), format_func=labels.get,
                          label_visibility="collapsed", key=view_key("comparison", name, CURRENT))
    if picked == CURRENT:
        return scenarios.active_name() or t("scenario_new"), scenarios.active_result()
    result, _ = scenarios.get_saved_model(picked)
    return picked, result


def _save_body():
    name = st.text_input(t("dialog_save_name"))
    existing = name in scenarios.get_saved_models_list()
    if st.button(t("btn_confirm"), type="primary", icon=":material/check:",
                 key="confirm-save-model"):
        if name == "":
            st.toast(t("dialog_save_error_empty"))
        elif name == t("scenario_current"):
            st.toast(t("dialog_save_error_reserved"))
        elif existing:
            st.toast(t("dialog_save_error_exists"))
        else:
            scenarios.save_active(name)
            st.rerun()


def save_dialog():
    # Built when opened, so the title follows the language.
    st.dialog(t("dialog_save_title"))(_save_body)()


def _on_select(all_params):
    if st.session_state["active_scenario"] is not None:
        scenarios.load(all_params, st.session_state["active_scenario"])


def scenario_selector(all_params, edit_page):
    """The active scenario among the saved ones; choosing one loads it. Changed sliders, simulated
    or not, are a new scenario, not saved: the selector shows "new scenario" (choosing a saved
    one discards it) and a warning stays below until it is saved, saying also when the sliders
    are not simulated yet; with it a link to ``edit_page`` and, once simulated, a save button
    (saving sliders not simulated would save the previous result)."""
    is_pending = scenarios.pending(all_params)
    st.session_state["active_scenario"] = None if is_pending else scenarios.active_name()
    st.selectbox(t("sidebar_scenario"), scenarios.get_saved_models_list(), key="active_scenario",
                 placeholder=t("scenario_new"), on_change=_on_select, args=(all_params,))
    if st.session_state["active_scenario"] is None:
        with st.container(border=True):
            notes = [t("sidebar_unsimulated")] if is_pending else []
            st.warning("\n\n".join([t("sidebar_unsaved"), *notes]), icon=":material/edit_note:")
            st.page_link(edit_page, label=t("sidebar_go_edit"), icon=":material/arrow_forward:")
            if not is_pending and st.button(t("btn_save"), type="primary", key="sidebar_save",
                                            icon=":material/save:"):
                save_dialog()


def _load_body(all_params):
    st.markdown(t("dialog_load_warning"))
    name = st.selectbox(t("dialog_load_name"), scenarios.get_saved_models_list(),
                        placeholder=t("dialog_load_placeholder"))
    if st.button(t("btn_confirm"), type="primary", icon=":material/check:",
                 key="confirm-get-saves-model"):
        if name is not None:
            scenarios.load(all_params, name)
        st.rerun()


def load_dialog(all_params):
    # Built when opened, so the title follows the language.
    st.dialog(t("dialog_load_title"))(_load_body)(all_params)
