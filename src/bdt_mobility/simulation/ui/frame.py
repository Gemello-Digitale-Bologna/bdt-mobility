"""Page frame: setup and CSS, the theme watcher and the sidebar with the menu."""

import streamlit as st

from bdt_mobility.simulation.ui import controls
from bdt_mobility.simulation.ui.i18n import LANGUAGES, get_lang, t
from bdt_mobility.simulation.ui.pages import edit
from bdt_mobility.simulation.ui.utils.style import PALETTES, dimension_color, theme, tint

#: The background of the app, light and dark: that of the tiles of the overview.
_BACKGROUND = {"light": "#ffffff", "dark": "#0e1117"}

# The CSS of the app. A dimension (widgets.dimension, a container keyed dim_<page>[-...]) sets
# --dimension and its tints (_dimension_css); these rules give it to what Streamlit draws in
# its primary color, by the kind of the buttons and the test ids of the widgets. No blank
# line: st.markdown would end the <style> there.
_CSS = """
    /* the sidebar holds the menu: it stays open (no option of st.set_page_config) */
    [data-testid="stSidebarCollapseButton"]{ display: none; }
    /* buttons beside a subheader: the subheader has 4px more padding below */
    div[class*="st-key-actions_"]{ margin-top: 12px; }
    /* the theme watcher draws nothing: no space for it */
    div.st-key-theme_watcher{ display: none; }
    /* a dimension: its title and the line below it */
    div[class*="st-key-heading_"] :is(h1, h2, h3){ color: var(--dimension); }
    div[class*="st-key-heading_"] [data-testid="stHeadingDivider"]{
        background-color: var(--dimension);
    }
    /* where Streamlit draws its primary color: the filled and the link buttons */
    div[class*="st-key-dim_"] button[kind="primary"]:not(:disabled){
        background-color: var(--dimension); border-color: var(--dimension);
    }
    div[class*="st-key-dim_"] button[kind="primary"]:not(:disabled):hover{
        filter: brightness(0.85);
    }
    div[class*="st-key-dim_"] button[kind="tertiary"]:not(:disabled){ color: var(--dimension); }
    /* its selectors: the option chosen, the toggles and checkboxes on, the slider thumbs */
    div[class*="st-key-dim_"] button[kind="segmented_controlActive"]:not(:disabled){
        background-color: var(--dimension-tint); border-color: var(--dimension);
        color: var(--dimension);
    }
    div[class*="st-key-dim_"] button[kind="segmented_controlActive"]:not(:disabled):hover{
        background-color: var(--dimension-tint-strong);
    }
    div[class*="st-key-dim_"] [data-testid="stCheckbox"] label:has(input:checked) > :first-child{
        background-color: var(--dimension); border-color: var(--dimension);
    }
    div[class*="st-key-dim_"] [data-testid="stSlider"] [role="slider"]{
        background-color: var(--dimension);
    }
    /* the track: Streamlit fills it with a gradient computed in JavaScript, which CSS cannot
       recolor; the whole track in the light color, the thumbs tell the value */
    div[class*="st-key-dim_"] [data-testid="stSlider"] div:has(> [role="slider"]){
        background: var(--dimension-tint-strong) !important;
    }
    div[class*="st-key-dim_"] [data-testid="stSliderThumbValue"]{ color: var(--dimension); }
    div[class*="st-key-dim_"] [role="slider"]:focus-visible{
        box-shadow: 0 0 0 0.2rem var(--dimension-tint-strong);
    }
    /* the menus: their border when open, the tags of the options chosen */
    div[class*="st-key-dim_"] [data-baseweb="select"] > div:focus-within{
        border-color: var(--dimension) !important;
    }
    div[class*="st-key-dim_"] [data-baseweb="tag"]{ background-color: var(--dimension); }
    /* a row of the overview: on the light color, its tiles on the background, a bold title */
    div[class*="st-key-dim_"][class*="-tinted"]{
        background-color: var(--dimension-tint); border-radius: 0.75rem; padding: 1rem;
    }
    div[class*="st-key-tile_"]{ background-color: BACKGROUND; }
    div[class*="st-key-tile_"] [data-testid="stMetricLabel"] p{
        font-size: 1rem; font-weight: 600;
    }
"""


def _dimension_css():
    """The variables of each dimension, in the colors of the theme (``PALETTES``)."""
    return "".join(
        f'.st-key-dim_{page}, [class*="st-key-dim_{page}-"]{{ '
        f"--dimension: {dimension_color(page)}; --dimension-tint: {tint(0.1, page)}; "
        f"--dimension-tint-strong: {tint(0.2, page)}; }}\n"
        for page in PALETTES)


def setup():
    st.set_page_config(
        page_title=t("dashboard_title"),
        layout="wide",
        initial_sidebar_state="expanded"
    )


def style():
    """The CSS of the app; after :func:`watch_theme`, for the colors of the theme."""
    css = _CSS.replace("BACKGROUND", _BACKGROUND[theme()]) + _dimension_css()
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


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


#: The languages, by the label of the selector: ``IT``, ``EN``.
_LANGUAGES = {lang.upper(): lang for lang in LANGUAGES}


def _set_language():
    st.session_state["__lang__"] = _LANGUAGES[st.session_state["language"]]


def sidebar(sections, all_params):
    """The whole frame, in the sidebar: title, the menu of the pages, the active scenario and
    the language. The menu is drawn here (``st.navigation`` hidden) so that the title tops it:
    ``sections`` as ``(title, pages)``, a title the key of a heading or ``None``."""
    with st.sidebar:
        st.subheader(t("dashboard_title"))
        for title, pages in sections:
            if title:
                st.caption(t(title).upper())
            for p in pages:
                st.page_link(p)
        st.divider()
        edit_page = next(p for _, pages in sections for p in pages if p.url_path == edit.EDIT)
        controls.scenario_selector(all_params, edit_page)
        # a callback, not st.rerun(): it runs before the script, so the whole run is translated
        st.radio("Language", list(_LANGUAGES), index=list(_LANGUAGES.values()).index(get_lang()),
                 horizontal=True, label_visibility="collapsed", key="language",
                 on_change=_set_language)
