"""The two zone / statistical-area crosswalks (inside and outside the ZOI) split each area's surface."""

import pandas as pd
import pytest

from bdt_mobility.utils.paths import PathRegistry

pytestmark = pytest.mark.simulation


def test_each_area_surface_splits_across_inside_and_outside():
    weights = pd.concat(
        pd.read_parquet(path, columns=["codice_area_statistica", "perc_area_intersect"])
        for path in (PathRegistry.MAP_AS_ZONEPUMS, PathRegistry.MAP_AS_ZONEPUMS_OUTSIDE)
    )
    per_area = weights.groupby("codice_area_statistica")["perc_area_intersect"].sum()
    assert per_area.to_numpy() == pytest.approx(1.0, abs=1e-3)
