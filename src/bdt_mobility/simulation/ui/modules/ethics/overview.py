"""What the fragility module shows of a scenario in the overview (a tile per case) and in the
comparison (a row per case), from the levels of the statistical areas in the output."""

from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.modules.ethics.indicators import case_indicators, level_changes
from bdt_mobility.simulation.ui.modules.ethics.pages import ETHICS
from bdt_mobility.simulation.ui.state.views import view
from bdt_mobility.simulation.ui.utils.format import ComparisonRow, fmt


def overview_rows(ctx, result):
    """One tile per case: the statistical areas raised a fragility level, out of all; the change
    of the areas in the two highest levels, the residents of the raised areas; a tile opens the
    page on its case."""
    if not (ctx.schema.ethics_enabled and result.ethics_data):
        return []
    tiles = []
    for case in ctx.schema.ethical_cases:
        k = case_indicators(result.ethics_data[case])
        net = k.high.delta
        raised = k.raised
        tiles.append(dict(
            key=f"case_{case}", state={view("ethics", "case"): case},
            label=t("overview_case_worse").format(case=t(f"ethical_case_{case}")),
            value=t("overview_of").format(n=raised, total=k.areas),
            delta=t("overview_high").format(net=f"{net:+d}" if net else "0", before=k.high.before,
                                            after=k.high.after),
            delta_color="inverse" if net else "off", delta_arrow="auto" if net else "off",
            help=t("overview_case_help").format(total=k.areas,
                                                residents=fmt(k.raised_residents))))
    return [dict(title=t("overview_ethics"), caption=t("overview_ethics_caption"),
                 page=ETHICS, tiles=tiles)]


def comparison_rows(ctx, a, b):
    """Per case, the areas at a high level in each scenario, and how many areas are at a higher
    or a lower level in the scenario than in the reference ``a``."""
    if not (ctx.schema.ethics_enabled and a.ethics_data and b.ethics_data):
        return []
    rows = []
    for case in ctx.schema.ethical_cases:
        da, db = a.ethics_data[case], b.ethics_data[case]
        ha, hb = case_indicators(da).high.after, case_indicators(db).high.after
        moves = level_changes(da, db)
        up, down = moves.up, moves.down
        net, moved = hb - ha, up - down
        tone = -1 if (net or moved) > 0 else 1 if (net or moved) < 0 else 0
        text = (t("comparison_unchanged") if not (net or up or down) else
                t("comparison_levels").format(net=f"{net:+d}" if net else "0", up=up, down=down))
        rows.append(ComparisonRow(t("overview_ethics"), t(f"ethical_case_{case}"),
                     t("comparison_high").format(n=ha), t("comparison_high").format(n=hb),
                     text, tone))
    return rows
