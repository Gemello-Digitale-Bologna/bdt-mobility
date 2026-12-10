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

import streamlit as st

from bdt_mobility.simulation.session_lang import t
from bdt_mobility.simulation.ui import page
from bdt_mobility.simulation.ui.data import load_context
from bdt_mobility.simulation.ui.modules.ethics import pages as ethics_pages
from bdt_mobility.simulation.ui.modules.transport import pages as transport_pages
from bdt_mobility.simulation.ui.pages import comparison, edit, overview
from bdt_mobility.simulation.ui.state import pins, scenarios
from bdt_mobility.simulation.ui.state.views import keep_view_state

page.setup()

ctx = load_context()

params = scenarios.build_params(ctx.schema)
all_params = scenarios.flatten(params)
scenarios.restore_widget_state(all_params)
keep_view_state()
scenarios.init_session(all_params)

page.style()
page.watch_theme()

# Function pages: the url_path is the page id (AppTest selects a page by it).
pages = [
    st.Page(lambda: overview.render(ctx, pages_by_path), title=t("nav_overview"),
            icon=":material/dashboard:", url_path="overview", default=True),
    st.Page(lambda: edit.render(ctx, params, all_params), title=t("nav_edit"),
            icon=":material/tune:", url_path="edit"),
    st.Page(lambda: transport_pages.transport_page(ctx), title=t("nav_transport"),
            icon=":material/directions_car:", url_path="transport"),
    st.Page(lambda: transport_pages.emissions_page(ctx), title=t("nav_emissions"),
            icon=":material/co2:", url_path="emissions"),
]
if ctx.schema.ethics_enabled:
    pages.append(st.Page(lambda: ethics_pages.ethics_page(ctx), title=t("nav_ethics"),
                         icon=":material/diversity_3:", url_path="ethics"))
n_pinned = len(pins.pins())
pages.append(st.Page(lambda: comparison.render(ctx),
                     title=t("nav_comparison") + (f" ({n_pinned})" if n_pinned else ""),
                     icon=":material/compare:", url_path="comparison"))
pages_by_path = {p.url_path: p for p in pages}  # read by the overview, when it runs
navigation = st.navigation(pages, position="hidden")
page.sidebar(pages, all_params)
navigation.run()
