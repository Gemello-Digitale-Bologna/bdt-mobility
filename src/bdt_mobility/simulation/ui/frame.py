"""Page frame: setup and CSS, the theme watcher and the sidebar with the menu."""

import streamlit as st

from bdt_mobility.simulation.ui import controls
from bdt_mobility.simulation.ui.i18n import LANGUAGES, get_lang, t
from bdt_mobility.simulation.ui.pages import edit


def setup():
    st.set_page_config(
        page_title=t("dashboard_title"),
        layout="wide",
        initial_sidebar_state="expanded"
    )


def style():
    st.markdown(
        """
    <style>
        /* the sidebar holds the menu: it stays open (no option of st.set_page_config) */
        [data-testid="stSidebarCollapseButton"]{
            display: none;
        }
        /* buttons beside a subheader: the subheader has 4px more padding below */
        div[class*="st-key-actions_"]{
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
