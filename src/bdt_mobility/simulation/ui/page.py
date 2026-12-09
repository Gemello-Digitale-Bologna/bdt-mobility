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
        /* language selector beside the title: the title has more padding above */
        div.st-key-language{
            margin-top: 20px;
        }
        /* download buttons beside a subheader: the subheader has 4px more padding below */
        div[class*="st-key-download_"]{
            margin-top: 12px;
        }
        /* the theme watcher draws nothing: no space for it */
        div.st-key-theme_watcher{
            display: none;
        }
    </style>
    """,
        unsafe_allow_html=True
    )


# st.context.theme is stale after a theme switch (streamlit#11920) and the switch does not rerun:
# this reads the app background and reruns when it turns light/dark.
_THEME_JS = """
export default function({ data, setStateValue }) {
    const read = () => {
        const app = document.querySelector('.stApp') || document.body;
        const [r, g, b] = getComputedStyle(app).backgroundColor.match(/\\d+/g).map(Number);
        return 0.299 * r + 0.587 * g + 0.114 * b < 128 ? 'dark' : 'light';
    };
    let last = data;
    const check = () => {
        const type = read();
        if (type !== last) { last = type; setStateValue('type', type); }
    };
    check();
    const timer = setInterval(check, 500);
    return () => clearInterval(timer);
}
"""


def watch_theme():
    """Keep the app theme in the session (read by the plots); mount once per run, before them."""
    # Registered at mount: a registration at import is lost without a running server (AppTest).
    theme_watcher = st.components.v2.component("theme_watcher", js=_THEME_JS)
    fallback = st.context.theme.type or "light"
    result = theme_watcher(key="theme_watcher", data=st.session_state.get("__theme_type__", fallback),
                           default={"type": fallback}, on_type_change=lambda: None)
    st.session_state["__theme_type__"] = result.type


def title_and_language():
    col_title, col_lang = st.columns([6, 1], vertical_alignment="center")
    with col_title:
        st.title(t("dashboard_title"))
    with col_lang:
        lang_options = {"Italiano": "it", "English": "en"}
        current_lang = get_lang()
        current_label = [k for k, v in lang_options.items() if v == current_lang][0]
        selected_label = st.selectbox("Language", list(lang_options.keys()),
                                      index=list(lang_options.keys()).index(current_label),
                                      label_visibility="collapsed", key="language")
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
