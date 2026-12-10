"""Widgets shared by the pages: number format, titles with a row of buttons, the CSV download
dialog."""

import streamlit as st

from bdt_mobility.simulation.session_lang import get_lang, t


def fmt(x, decimals=0, *, sign=False):
    """``x`` with the separators of the language (``1.234,5`` in Italian); ``sign`` shows ``+``.
    The minus stays ASCII: ``st.metric`` reads the direction of a delta from it."""
    s = f"{x:{'+' if sign else ''},.{decimals}f}"
    if get_lang() == "it":
        s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    return s


#: Prefix of the keys of the widgets whose value outlives their page (:func:`view_key`).
VIEW = "view_"


def view_key(page, name, default):
    """Key of the widget ``name`` of ``page``, starting at ``default``: its value outlives the
    page (:func:`keep_view_state`). The widget takes no default of its own."""
    key = f"{VIEW}{page}_{name}"
    st.session_state.setdefault(key, default)
    return key


def keep_view_state():
    """Keep the settings of every page: Streamlit drops the state of the widgets not drawn in a
    run (those of the other pages), unless it is written back at every run."""
    for key in [k for k in st.session_state if str(k).startswith(VIEW)]:
        st.session_state[key] = st.session_state[key]


def title_with_actions(title, key, *, help=None):
    """Subheader (with its ``help``) beside a row of buttons in the right corner; returns the
    row, a container keyed ``actions_<key>``."""
    # Columns, so a long title wraps instead of pushing the buttons to a new line.
    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    with c1:
        st.subheader(title, help=help)
    return c2.container(horizontal=True, horizontal_alignment="right", key=f"actions_{key}")


def _download_js(file_name, df):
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
            <button type="button" id="picker">Download</button>
            <script>
                const name = '%s';
                const blob = new Blob([`%s`], {type: 'text/csv'});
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
            """ % (file_name, df.to_csv())


def _download_body(name, file_name, make_df, options):
    st.write(t("dialog_download_progress").format(name))
    flags = [st.checkbox(label, value=default) for label, default in options]
    df = make_df(*flags)
    st.iframe(_download_js(file_name, df), height=44)


def download_dialog(name, file_name, make_df, options=()):
    """CSV of ``make_df(*flags)``, one flag per ``(label, default)`` checkbox of ``options``."""
    # Built when opened, so the title follows the language.
    st.dialog(t("dialog_download_title"))(_download_body)(name, file_name, make_df, options)
