"""Widgets shared by the pages: the KPIs (a list or a table), titles with a row of buttons,
the containers and titles of a dimension, the CSV download dialog.

The buttons of the dashboard follow one style, with an icon saying what they do:

- ``type="primary"`` (red): an action that does something: simulate, save, load, download, pin,
  confirm;
- ``type="secondary"`` (outlined): an action that takes something away: unpin, clear;
- ``type="tertiary"`` (text) or ``st.page_link``: a move to another page, with an arrow.
"""

import json
from contextlib import contextmanager

import pandas as pd
import streamlit as st

from bdt_mobility.simulation.ui.i18n import t
from bdt_mobility.simulation.ui.utils.format import fmt
from bdt_mobility.simulation.ui.utils.style import current_dimension, in_dimension


def _kpis(schema, result, groups=None):
    """``(group label, KPI label, value as text)`` of the KPIs of the result, as the model names
    and groups them (``schema.kpi_groups``); only the groups for which ``groups(group)`` is
    true, when given."""
    for group in schema.kpi_groups:
        if groups is None or groups(group):
            for name, label in group["kpis"].items():
                if name in result.kpis:
                    value = result.kpis[name]
                    yield group["label"], label, fmt(value, 0 if float(value).is_integer() else 2)


def kpi_list(schema, result, groups=None):
    """The KPIs of :func:`_kpis` as a list under the name of each group."""
    shown = None
    for group, label, value in _kpis(schema, result, groups):
        if group != shown:
            st.markdown(f"**{group}**")
            shown = group
        st.markdown(f"- {label}: {value}")


def kpi_table(schema, result, groups=None):
    """The KPIs of :func:`_kpis` as a :func:`table`, a row each."""
    table(_kpis(schema, result, groups),
          [t("kpi_table_group"), t("kpi_table_name"), t("kpi_table_value")])


def table(rows, columns):
    """A table of ``rows`` under ``columns``, as tall as its rows (no scroll): the indicators
    at the top of a page."""
    st.table(pd.DataFrame(list(rows), columns=columns), hide_index=True, border="horizontal")


@contextmanager
def dimension(page, key=None, *, tinted=False):
    """A container in the dimension of ``page`` (a key of ``utils.style.PALETTES``): its titles,
    buttons and selectors (``frame.style``) and its figures in its color; ``key`` tells apart
    more containers of the dimension in a run; ``tinted``, on its light color, as a row of the
    overview."""
    name = f"dim_{page}" + (f"-{key}" if key else "") + ("-tinted" if tinted else "")
    with in_dimension(page), st.container(key=name):
        yield


def dimension_title(title, heading=st.header):
    """The title of the current dimension in its color, underlined (:func:`dimension`)."""
    with st.container(key=f"heading_{current_dimension()}"):
        heading(title, divider="gray")  # the line, in the color of the dimension


def title_row(key):
    """A row for a subheader and, in its right corner, a row of buttons (a container keyed
    ``actions_<key>``); returns both, to fill in any order."""
    # Columns, so a long title wraps instead of pushing the buttons to a new line.
    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    return c1, c2.container(horizontal=True, horizontal_alignment="right", key=f"actions_{key}")


def title_with_actions(title, key, *, help=None):
    """Subheader (with its ``help``) beside a row of buttons in the right corner; returns the
    row (:func:`title_row`)."""
    c_title, actions = title_row(key)
    c_title.subheader(title, help=help)
    return actions


def _js_string(text):
    """``text`` as a JavaScript string inside a ``<script>``: JSON, without ``</``."""
    return json.dumps(text).replace("</", "<\\/")


def _download_js(label, file_name, df):
    return """
            <style>
                body { margin: 0; }
                /* Streamlit primary button */
                #picker {
                    background-color: rgb(255, 75, 75);
                    border: 1px solid rgb(255, 75, 75);
                    border-radius: 0.5rem;
                    color: white;
                    cursor: pointer;
                    font-family: "Source Sans", sans-serif;
                    font-size: 1rem;
                    line-height: 1.6;
                    min-height: 2.5rem;
                    padding: 0.25rem 0.75rem;
                }
                #picker:hover { filter: brightness(0.92); }
                #picker:focus-visible { outline: 2px solid rgba(255, 75, 75, 0.5); outline-offset: 2px; }
            </style>
            <button type="button" id="picker">&darr;&nbsp; %s</button>
            <script>
                const name = %s;
                const blob = new Blob([%s], {type: 'text/csv'});
                const close = () => parent.document.querySelector('[aria-label="Close"]').click();
                async function run() {
                    if (window.showSaveFilePicker) {
                        const handle = await showSaveFilePicker({
                            suggestedName: name,
                            types: [{
                                description: 'CSV Data',
                                accept: {'text/plain': ['.csv']},
                            }],
                        });
                        const writableStream = await handle.createWritable();
                        await writableStream.write(blob);
                        await writableStream.close();
                        close();
                    } else {
                        // Firefox, Safari: no file picker, plain download from the app page, outside
                        // the sandbox and the dialog
                        const doc = parent.document;
                        const a = doc.createElement('a');
                        a.href = parent.URL.createObjectURL(new parent.Blob([blob], {type: 'text/csv'}));
                        a.download = name;
                        doc.body.appendChild(a);
                        a.click();
                        a.remove();
                        setTimeout(() => parent.URL.revokeObjectURL(a.href), 60000);
                        close();
                    }
                }
                document.getElementById("picker").onclick = run
                // the srcdoc iframe does not load the app font; Firefox may refuse a font of another
                // document
                try {
                    parent.document.fonts.forEach(f => {
                        if (f.family.includes('Source Sans')) document.fonts.add(f)
                    })
                } catch (e) {}
            </script>
            """ % (label, _js_string(file_name), _js_string(df.to_csv()))


def _download_body(name, file_name, make_df, options):
    st.write(t("dialog_download_progress").format(name))
    flags = [st.checkbox(label, value=default) for label, default in options]
    df = make_df(*flags)
    st.iframe(_download_js(t("btn_download"), file_name, df), height=44)


def download_dialog(name, file_name, make_df, options=()):
    """CSV of ``make_df(*flags)``, one flag per ``(label, default)`` checkbox of ``options``."""
    # Built when opened, so the title follows the language.
    st.dialog(t("dialog_download_title"))(_download_body)(name, file_name, make_df, options)
