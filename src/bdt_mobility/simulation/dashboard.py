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

from bdt_mobility.simulation.ui import page, scenarios
from bdt_mobility.simulation.ui.data import load_context
from bdt_mobility.simulation.ui.pages import comparison, simulation
from bdt_mobility.simulation.view import set_map

page.setup()

ctx = load_context()
set_map(ctx.zones)

params = scenarios.build_params(ctx.schema)
all_params = scenarios.flatten(params)
scenarios.restore_widget_state(all_params)
scenarios.init_session(all_params)

page.style()
page.title_and_language()
page.watch_theme()
zone, time = page.toolbar(ctx, all_params)

if page.current_view() == page.COMPARISON:
    comparison.render(ctx, zone, time)
elif page.current_view() == page.SIMULATION:
    simulation.render(ctx, params, all_params, zone, time)
