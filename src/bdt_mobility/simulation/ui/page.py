"""Page frame: setup and CSS, title and language, the toolbar and navigation between views."""

import streamlit as st

from bdt_mobility.simulation.session_lang import get_lang, t
from bdt_mobility.simulation.ui import scenarios
from bdt_mobility.simulation.ui.components import transport
from bdt_mobility.simulation.ui.widgets import st_horizontal

# Views; the values are the ones the session state always held.
SIMULATION = "Simulazione"
COMPARISON = "Comparazione"


def setup():
    st.set_page_config(
        page_title=t("dashboard_title"),
        layout="wide",
        initial_sidebar_state="collapsed"
    )


def style():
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


def title_and_language():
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


def current_view():
    return st.session_state['__selected__']


def go_to(view):
    st.session_state['__selected__'] = view
    st.rerun()


def toolbar(ctx, all_params):
    """Buttons of the view and the visualization settings; returns the zone selection and the
    time window of the plots."""
    c_buttons, c_viz = st.columns([3, 0.75])
    with c_viz:
        zone, time = transport.viz_settings(ctx)
    with c_buttons:
        if current_view() == COMPARISON:
            if st.button(t("btn_back"), type="primary"):
                go_to(SIMULATION)
        else:
            with st_horizontal():
                if st.button(t("btn_save"), type="primary"):
                    scenarios.save_dialog()
                if st.button(t("btn_load"), type="primary"):
                    scenarios.load_dialog(all_params)
                if st.button(t("btn_compare"), type="primary"):
                    go_to(COMPARISON)
    return zone, time
