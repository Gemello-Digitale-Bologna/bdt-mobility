"""Connection to the model (adapter, error handling) and the context every page reads."""

import logging
import os
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import streamlit as st

from bdt_mobility.simulation.adapter import (
    AdapterError,
    DashboardSchema,
    InvalidParameters,
    MobilityAdapter,
)
from bdt_mobility.simulation.ui.i18n import get_lang, t


@st.cache_resource(show_spinner=False)
def get_adapter() -> MobilityAdapter:
    """One adapter per process: over HTTP if ``BDT_MOBILITY_API_URL`` is set, else in-process.
    The environment is read here, when the adapter is built, not at import."""
    api_url = os.environ.get("BDT_MOBILITY_API_URL")
    if api_url:
        from bdt_mobility.simulation.http_adapter import HttpAdapter
        return HttpAdapter(api_url, os.environ.get("BDT_MOBILITY_MODEL_KEY", "bologna"))
    from bdt_mobility.simulation.local_adapter import LocalAdapter
    return LocalAdapter()


def guarded(fn, *args):
    """Call the model; on failure show a message (not a traceback) and stop this run.

    The next user interaction retries.
    """
    try:
        return fn(*args)
    except InvalidParameters as e:
        st.error(t("error_invalid_parameters").format(e))
    except AdapterError as e:
        logging.getLogger(__name__).warning("%s", e)
        st.error(t("error_service"))
    st.stop()


@st.cache_data(ttl=300, show_spinner=False)
def get_schema(lang):
    """Parameter schema, refreshed every 5 minutes (the API may restart with a new config)."""
    return get_adapter().schema(lang)


@dataclass(frozen=True)
class Context:
    """What the model offers, read once per run: the schema, the zones and, with ethics, the
    statistical areas."""

    schema: DashboardSchema
    zones: gpd.GeoDataFrame
    areas: gpd.GeoDataFrame
    in_zones: np.ndarray
    zones_to_names: dict
    names_in_to_zones: dict


def load_context() -> Context:
    # Shown only if it takes more than half a second: the first run, which loads the model.
    with st.spinner(t("spinner_loading_model")):
        schema = guarded(get_schema, get_lang())
        zones = guarded(get_adapter().zones)
        areas = guarded(get_adapter().areas)
    zones_to_names = dict(zip(zones["index"], zones["name"]))
    return Context(
        schema=schema,
        zones=zones,
        areas=areas,
        in_zones=zones["index"].to_numpy(),
        zones_to_names=zones_to_names,
        names_in_to_zones={name: z for z, name in zones_to_names.items()},
    )
