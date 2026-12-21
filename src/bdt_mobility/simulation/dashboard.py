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

from contextlib import nullcontext

import streamlit as st

from bdt_mobility.simulation.ui import frame
from bdt_mobility.simulation.ui.data import load_context
from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules import MODULES
from bdt_mobility.simulation.ui.pages import comparison, edit, overview
from bdt_mobility.simulation.ui.state import pins, scenarios
from bdt_mobility.simulation.ui.state.views import keep_view_state
from bdt_mobility.simulation.ui.utils.style import PALETTES
from bdt_mobility.simulation.ui.widgets import dimension

frame.setup()

ctx = load_context()

params = scenarios.build_params(ctx.schema)
all_params = scenarios.flatten(params)
scenarios.restore_widget_state(all_params)
keep_view_state()
scenarios.init_session(all_params)

frame.watch_theme()
frame.style()

# Function pages: the url_path is the page id (AppTest selects a page by it).
n_pinned = len(pins.pins())
common = [
    st.Page(lambda: overview.render(ctx, pages_by_path), title=t("nav_overview"),
            icon=":material/dashboard:", url_path="overview", default=True),
    st.Page(lambda: edit.render(ctx, params, all_params), title=t("nav_edit"),
            icon=":material/tune:", url_path=edit.EDIT),
    st.Page(lambda: comparison.render(ctx),
            title=t("nav_comparison") + (f" ({n_pinned})" if n_pinned else ""),
            icon=":material/compare:", url_path="comparison"),
]
# the menu: the common pages, then those of each module under its name (none: no heading)
sections = [(None, common), *((m.title, p) for m in MODULES if (p := m.pages(ctx)))]
pages = [page for _, section in sections for page in section]
pages_by_path = {p.url_path: p for p in pages}  # read by the overview, when it runs
navigation = st.navigation(pages, position="hidden")
frame.sidebar(sections, all_params)
# the page of a dimension in its color, the common pages as they are
with dimension(page) if (page := navigation.url_path) in PALETTES else nullcontext():
    navigation.run()
