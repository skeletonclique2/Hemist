# Shared layouts

## Hemist authenticated shell

Source: `app/frontend/streamlit_app.py` (`main`, `apply_theme`, `show_sidebar`)

Streamlit single-page shell with a fixed-width warm-paper sidebar, supplied SKEL Labs mark, HEMIST wordmark and product byline. Sidebar radio navigation selects Studio, Voice, Library, Learning or Activity. The main workspace uses a wide editorial canvas. Shared styling is defined in `apply_theme()`.

```python
def show_sidebar(profile: Optional[Dict[str, Any]]) -> str:
    with st.sidebar:
        st.markdown(
            f"""
            <div class="hemist-brand">
              <img class="hemist-brand-mark" src="{LOGO_URL}" alt="SKEL Labs signal mark">
              <div><div class="hemist-wordmark">HEMIST</div><div class="hemist-byline">A SKEL LABS PRODUCT</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _panel_label("Workspace")
        current = st.session_state.get("hemist_page_selector", "Studio")
        if current not in PAGES:
            current = "Studio"
        page = st.radio(
            "Workspace navigation",
            PAGES,
            index=PAGES.index(current),
            label_visibility="collapsed",
            key="hemist_page_selector",
        )
        identity = (profile or {}).get("identity", {})
        st.markdown('<p class="panel-label">Signed in</p>', unsafe_allow_html=True)
        st.markdown(f"**{identity.get('name', 'Your workspace')}**")
        st.button("Sign out", key="hemist_sign_out", use_container_width=True, on_click=_logout)
    return page
```

## Signed-out shell

Source: `app/frontend/streamlit_app.py` (`show_login`)

Two-column sign-in screen with the product wordmark and short product statement beside username/password controls. User provisioning is handled by the deployment; there is no signup route.
