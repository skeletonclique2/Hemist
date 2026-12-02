# Routes

Streamlit single-page application. No URL router is configured; the signed-in workspace uses sidebar navigation.

| State | Workspace choice | Rendered function | Main content |
|---|---|---|---|
| Signed out | — | `show_login()` | Branded username/password sign-in; provisioning remains deployment-managed |
| Signed in | Studio | `show_studio()` | Content-job form, recent jobs, status and selected-draft review |
| Signed in | Voice | `show_voice()` | Editable identity, expertise, audience, goals, pillars, style rules and writing samples |
| Signed in | Library | `show_library()` | Completed drafts, rendered Markdown, copyable Markdown and download |
| Signed in | Learning | `show_learning()` | Feedback evidence, policy candidates, offline evaluation recording and explicit promotion |
| Signed in | Activity | `show_activity()` | API service health, agents, workflow queue, job steps, actions and audit trail |

Entry file: `app/frontend/streamlit_app.py`; started by Streamlit in Docker Compose on port 8501. Backend routes are in `app/api/routes.py` under `/api/v1`.
