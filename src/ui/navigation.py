from __future__ import annotations

import streamlit as st


def nav_button(
    label: str,
    page: str,
    *,
    key: str,
    state: dict[str, object] | None = None,
    query_params: dict[str, object] | None = None,
) -> None:
    if not st.button(label, key=key):
        return
    for name, value in (state or {}).items():
        st.session_state[name] = value
    for name, value in (query_params or {}).items():
        st.query_params[name] = value
    st.switch_page(page)


def safe_page_link(page: str, label: str) -> None:
    try:
        st.page_link(page, label=label)
    except Exception:
        page_slug = page.replace("pages/", "").replace(".py", "")
        st.markdown(f"[{label}](./{page_slug})")
