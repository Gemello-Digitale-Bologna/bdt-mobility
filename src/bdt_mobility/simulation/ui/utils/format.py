"""Numbers in the format of the language."""

from bdt_mobility.simulation.session_lang import get_lang

__all__ = ["fmt"]


def fmt(x, decimals=0, *, sign=False):
    """``x`` with the separators of the language (``1.234,5`` in Italian); ``sign`` shows ``+``.
    The minus stays ASCII: ``st.metric`` reads the direction of a delta from it."""
    s = f"{x:{'+' if sign else ''},.{decimals}f}"
    if get_lang() == "it":
        s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    return s
