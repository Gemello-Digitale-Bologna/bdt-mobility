"""Widgets shared by the pages: a row of buttons, the CSV download dialog."""

from contextlib import contextmanager

import streamlit as st
import streamlit.components.v1 as components

from bdt_mobility.simulation.session_lang import t

HORIZONTAL_STYLE = """
<style class="hide-element">
    /* Hides the style container and removes the extra spacing */
    .element-container:has(.hide-element) {
        display: none;
    }
    /*
        The selector for >.element-container is necessary to avoid selecting the whole
        body of the streamlit app, which is also a stVerticalBlock.
    */
    div[data-testid="stVerticalBlock"]:has(> .element-container .horizontal-marker) {
        display: flex;
        flex-direction: row !important;
        flex-wrap: wrap;
        gap: 0.5rem;
        align-items: baseline;
    }
    /* Buttons and their parent container all have a width of 704px, which we need to override */
    div[data-testid="stVerticalBlock"]:has(> .element-container .horizontal-marker) div {
        width: max-content !important;
    }
    /* Just an example of how you would style buttons, if desired */
    /*
    div[data-testid="stVerticalBlock"]:has(> .element-container .horizontal-marker) button {
        border-color: red;
    }
    */
</style>
"""

@contextmanager
def st_horizontal():
    st.markdown(HORIZONTAL_STYLE, unsafe_allow_html=True)
    with st.container():
        st.markdown('<span class="hide-element horizontal-marker"></span>', unsafe_allow_html=True)
        yield


def title_with_download(title, key=None):
    """Subheader; with ``key`` a download button beside it. Whether the button was clicked."""
    if key is None:
        st.subheader(title)
        return False
    c1, c2 = st.columns([3,1])
    with c1:
        st.subheader(title)
    with c2:
        return st.button(t("btn_download"), type="primary", key=key)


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


def _download_body(name, file_name, df_function):
    st.write(t("dialog_download_progress").format(name))
    include_reference = st.checkbox(t("dialog_download_include_ref"), value=True)
    include_modified = st.checkbox(t("dialog_download_include_mod"), value=True)
    include_zones = st.checkbox(t("dialog_download_include_zones"), value=False)
    df = df_function(include_reference, include_modified, include_zones)
    components.html(_download_js(file_name, df), height=44)


def download_dialog(name, file_name, df_function):
    # Built when opened, so the title follows the language.
    st.dialog(t("dialog_download_title"))(_download_body)(name, file_name, df_function)
