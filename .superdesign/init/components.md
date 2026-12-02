# Shared UI components

The project uses Streamlit 1.28.1 (`requirements.txt`), not a JavaScript component framework. UI is authored in one module, `app/frontend/streamlit_app.py`; there is no local reusable component library.

## Shared display and form patterns

- `apply_theme()` injects app-wide CSS tokens and Streamlit primitive styling.
- `_heading(kicker, title, description)` renders consistent section headings.
- `_panel_label(text)` renders the mono utility label.
- `_render_artifacts(job_id, artifacts, prefix)` renders Markdown, a copyable code block, and a Markdown download button.
- `_feedback_form(job, prefix)` sends authored feedback to `/content-jobs/{job_id}/feedback`.

These are Python functions in `app/frontend/streamlit_app.py`, not independent HTML components.

## Copyable artifact pattern

```python
with st.expander("Copyable Markdown", expanded=False):
    st.caption("Use the copy control on the code block, or select the text and copy it.")
    st.code(content, language="markdown")
st.download_button(
    "Download Markdown",
    data=content,
    file_name=f"hemist-{job_id[:8]}-{index + 1}.md",
    mime="text/markdown",
    key=f"{prefix}-download-{artifact.get('id', index)}",
)
```
