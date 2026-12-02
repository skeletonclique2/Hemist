# Page dependencies

The UI is implemented in one Streamlit module, `app/frontend/streamlit_app.py`, with shared CSS in `apply_theme()` and shared API helpers in `api_request()`.

## Signed-out / Sign in

Entry: `show_login()`

Dependencies: Streamlit columns/form controls, SKEL Labs signal-mark URL, `AUTH_URL`.

## Signed-in / Studio

Entry: `main()` → `show_studio()` → `_show_job_detail()`

Dependencies: `/profile`, `/workflows`, `/content-jobs`, `/content-jobs/{id}/steps`, `/artifacts`, `/audit`, `/feedback`, `/approve`, `/cancel`, `/retry`; copyable Markdown and `.md` download.

## Signed-in / Voice

Entry: `show_voice()`

Dependencies: `/profile` GET/PATCH. Profile data is stored through `app/core/profile.py`; in Docker Compose it is backed by the `hemist_profile_data` volume.

## Signed-in / Library

Entry: `show_library()`

Dependencies: `/workflows`, `/content-jobs/{id}/artifacts`, `/content-jobs/{id}/feedback`.

## Signed-in / Learning

Entry: `show_learning()`

Dependencies: `/learning/feedback`, `/learning/policies`, `/learning/policies/{id}/evaluations`, `/evaluate`, `/promote`. Candidate promotion is gated by a recorded passing evaluation and an explicit admin action.

## Signed-in / Activity

Entry: `show_activity()`

Dependencies: `/system/status`, `/agents`, `/workflows`, content-job actions and audit endpoints.
