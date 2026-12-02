# Theme tokens

## Current theme summary

- Warm paper: `#F2EFE8`
- Near-black ink: `#181817`
- Wine-plum primary: `#6F355C` (white-paper foreground; 7.8:1 contrast on paper)
- Muted stone: `#C8C1B6`
- Display: Archivo with system sans fallback
- Body: Inter with system sans fallback
- Utility labels: IBM Plex Mono with system monospace fallback
- Surface treatment: flat warm-paper canvas, fine stone dividers, restrained 2px corners, editorial spacing
- Framework: Streamlit 1.28.1; app-wide CSS is injected by `apply_theme()` in `app/frontend/streamlit_app.py`

The official SKEL Labs mark is retained as the supplied SVG and hue-shifted in the Hemist interface to match the requested plum accent.
