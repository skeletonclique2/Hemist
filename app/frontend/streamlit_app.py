"""Hemist local-first writing studio UI."""

from __future__ import annotations

import os
import uuid
import base64
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import requests
import streamlit as st


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1").rstrip("/")
AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8000/auth/login")
_LOGO_PATH = Path(__file__).parent / "assets" / "hemist-mark.svg"
LOGO_URL = "data:image/svg+xml;base64," + base64.b64encode(_LOGO_PATH.read_bytes()).decode("ascii")
PAGES = ["Studio", "Voice", "Library", "Learning", "Activity"]
ACTIVE_STATUSES = {"queued", "claimed", "retrying", "running"}
FEEDBACK_SIGNALS = ["quality", "factuality", "usefulness", "citation_quality", "originality", "safety"]
# Mirrors app/core/formats.py: key -> (label, suggested length in words).
FORMAT_OPTIONS = {
    "article": ("Article · researched explainer", 1500),
    "essay": ("Essay · thesis-led argument", 1400),
    "linkedin_post": ("LinkedIn post · short and cited", 250),
    "newsletter": ("Newsletter issue · 3-5 cited items", 900),
}
MEDIA_TYPES = {"cover_image", "stock_image"}

st.set_page_config(page_title="Hemist · SKEL Labs", layout="wide")


def apply_theme() -> None:
    """Apply the Hemist / SKEL Labs visual system to Streamlit primitives."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700;800&family=IBM+Plex+Mono:wght@400;500&family=Inter:wght@400;500;600&display=swap');
        :root {
          --paper: #F2EFE8;
          --ink: #181817;
          --plum: #6F355C;
          --stone: #C8C1B6;
          --muted: #625E58;
          --white: #FBFAF7;
        }
        html, body, [class*="css"] { font-family: 'Inter', system-ui, sans-serif; }
        .stApp { background: var(--paper); color: var(--ink); }
        header[data-testid="stHeader"] { background: rgba(242,239,232,.94); }
        #MainMenu, footer, [data-testid="stDeployButton"] { visibility: hidden; }
        .block-container { max-width: 1440px; padding: 2.7rem 3.2rem 4rem; }
        section[data-testid="stSidebar"] { background: var(--paper); border-right: 1px solid var(--stone); min-width: 252px; }
        section[data-testid="stSidebar"] > div { padding: 1.7rem 1.2rem; }
        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: .65rem; }
        h1, h2, h3, [data-testid="stMetricValue"] { color: var(--ink); }
        h1, h2, h3 { font-family: 'Archivo', 'Arial Black', sans-serif; letter-spacing: -.035em; }
        h1 { font-size: clamp(2.5rem, 4.2vw, 4rem); line-height: 1.04; }
        h2 { font-size: 1.7rem; }
        .stApp, .stApp p, .stApp label, .stApp li, .stApp div { color: var(--ink); }
        .stApp [data-testid="stWidgetLabel"], .stApp [data-testid="stWidgetLabel"] p,
        .stApp [data-testid="stMarkdownContainer"] p { color:var(--ink); }
        .eyebrow, .mono-label, [data-testid="stMetricLabel"] {
          font-family: 'IBM Plex Mono', ui-monospace, monospace !important;
          font-size: .68rem !important; font-weight: 500; letter-spacing: .13em;
          text-transform: uppercase; color: var(--muted) !important;
        }
        .hemist-brand { display:flex; align-items:center; gap:.75rem; padding:.25rem .15rem 2.8rem; }
        .hemist-brand img { width:2.55rem; height:2.55rem; object-fit:contain; }
        .hemist-brand-mark { display:block; }
        .hemist-wordmark { font: 700 1.24rem/1 'Archivo', 'Arial Black', sans-serif; letter-spacing:-.03em; }
        .hemist-byline { margin-top:.4rem; font: 500 .55rem/1 'IBM Plex Mono', monospace; letter-spacing:.12em; }
        .hemist-main-brand { display:flex; align-items:center; gap:.75rem; margin:0 0 1.4rem; padding-bottom:1rem; border-bottom:1px solid var(--stone); }
        .hemist-main-brand img { width:2.7rem; height:2.7rem; object-fit:contain; }
        .hemist-main-brand .hemist-wordmark { font-size:1.02rem; }
        .hemist-main-brand .hemist-byline { font-size:.52rem; }
        .page-heading { margin:0 0 .8rem; font:600 clamp(2.5rem,4vw,3.8rem)/1.04 'Archivo','Arial Black',sans-serif; letter-spacing:-.04em; }
        .page-deck { max-width:54rem; margin:0 0 2.1rem; color:#514d47; font-size:1rem; line-height:1.7; }
        .panel-label { margin:0 0 .8rem; font:500 .66rem/1.3 'IBM Plex Mono',monospace; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); }
        .soft-panel { background:rgba(255,255,255,.38); border:1px solid var(--stone); padding:1.15rem 1.25rem; }
        .job-row { border-top:1px solid var(--stone); padding:.9rem 0; }
        .muted { color:var(--muted); }
        [data-testid="stSidebar"] div[role="radiogroup"] { gap:.3rem; }
        [data-testid="stSidebar"] div[role="radiogroup"] > label {
          border-left:2px solid transparent; padding:.55rem .65rem; margin:0;
          color:var(--ink) !important;
          transition:background .15s ease,border-color .15s ease;
        }
        [data-testid="stSidebar"] div[role="radiogroup"] > label p { color:var(--ink) !important; }
        [data-testid="stSidebar"] div[role="radiogroup"] > label:hover { background:rgba(111,53,92,.06); }
        [data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
          border-left-color:var(--plum); background:rgba(111,53,92,.08); font-weight:600;
        }
        [data-testid="stSidebar"] div[role="radiogroup"] input { accent-color:var(--plum); }
        .stButton > button, [data-testid="stDownloadButton"] > button {
          min-height:2.65rem; border-radius:2px; border:1px solid var(--ink);
          background:transparent; color:var(--ink); font-weight:600;
          transition:transform .15s ease,background .15s ease;
        }
        .stButton > button:hover, [data-testid="stDownloadButton"] > button:hover {
          background:rgba(111,53,92,.08); border-color:var(--plum); color:var(--plum);
        }
        [data-testid="stFormSubmitButton"] > button, .stButton > button[kind="primary"] {
          min-height:2.8rem; border-radius:2px; border:1px solid var(--plum);
          background:var(--plum); color:var(--paper); font-weight:600;
          transition:transform .15s ease,background .15s ease;
        }
        [data-testid="stFormSubmitButton"] > button:hover, .stButton > button[kind="primary"]:hover {
          background:#5B2B4B; border-color:#5B2B4B; color:#fff; transform:translateY(-1px);
        }
        .stButton > button:focus, [data-testid="stFormSubmitButton"] > button:focus,
        input:focus, textarea:focus, select:focus, button:focus-visible {
          outline:2px solid var(--ink) !important; outline-offset:2px !important; box-shadow:none !important;
        }
        input, textarea, [data-baseweb="select"] > div {
          border-radius:2px !important; background-color:var(--white) !important;
          color:var(--ink) !important; -webkit-text-fill-color:var(--ink) !important;
        }
        input::placeholder, textarea::placeholder { color:#625E58 !important; opacity:1; }
        [data-baseweb="select"] *, [data-baseweb="input"] *, [data-baseweb="textarea"] * { color:var(--ink) !important; }
        [role="listbox"], [role="option"] { background:var(--white) !important; color:var(--ink) !important; }
        [data-testid="stTextArea"] textarea { line-height:1.55; }
        [data-testid="stSlider"] [role="slider"] { background:var(--plum); border-color:var(--plum); }
        [data-testid="stExpander"] { border:1px solid var(--stone); border-radius:2px; background:rgba(255,255,255,.2); }
        [data-testid="stMetric"] { border-top:1px solid var(--stone); padding-top:.7rem; }
        [data-testid="stCode"] { border:1px solid var(--stone); border-radius:2px; }
        hr { border-color:var(--stone); }
        a { color:var(--plum); }
        @media (max-width: 850px) {
          .block-container { padding:1.5rem 1.25rem 3rem; }
          .hemist-brand { padding-bottom:1.2rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_headers() -> Dict[str, str]:
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def auth_headers() -> Dict[str, str]:
    """Compatibility alias used by approval and audit controls."""
    return get_headers()


def api_request(
    method: str,
    path: str,
    *,
    base_url: Optional[str] = None,
    **kwargs: Any,
) -> Tuple[Optional[Any], Optional[str], Optional[int]]:
    """Make an authenticated API request and normalize network/API errors."""
    url = f"{(base_url or API_BASE_URL).rstrip('/')}/{path.lstrip('/')}"
    try:
        response = requests.request(
            method,
            url,
            headers={**get_headers(), **kwargs.pop("headers", {})},
            timeout=15,
            **kwargs,
        )
    except requests.RequestException as exc:
        return None, f"Hemist could not reach the local service: {exc}", None
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if response.status_code == 401:
        st.session_state.pop("token", None)
        return None, "Your session expired. Sign in again to continue.", 401
    if not response.ok:
        detail = payload.get("detail") if isinstance(payload, dict) else None
        message = detail or response.text or f"Request failed ({response.status_code})."
        return None, str(message), response.status_code
    return payload, None, response.status_code


def _profile() -> Optional[Dict[str, Any]]:
    data, error, _ = api_request("GET", "/profile")
    if error:
        st.error(error)
        return None
    return data if isinstance(data, dict) else {}


def _workflows(show_error: bool = True) -> List[Dict[str, Any]]:
    data, error, _ = api_request("GET", "/workflows")
    if error:
        if show_error:
            st.error(error)
        return []
    if not isinstance(data, list):
        return []
    return sorted(data, key=lambda item: item.get("created_at") or "", reverse=True)


def _content_jobs(workflows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    jobs = []
    for workflow in workflows:
        data = workflow.get("input") or {}
        name = workflow.get("name", "")
        if isinstance(data, dict) and data.get("topic"):
            jobs.append(workflow)
        elif name.startswith("Content job:"):
            jobs.append(workflow)
    return jobs


def _topic(job: Dict[str, Any]) -> str:
    data = job.get("input") or {}
    if isinstance(data, dict) and data.get("topic"):
        return str(data["topic"])
    return str(job.get("name", "Content draft")).removeprefix("Content job:").strip()


def _set_page(page: str) -> None:
    """Streamlit navigation callback; callbacks run before the next render."""
    st.session_state["hemist_page_selector"] = page


def _logout() -> None:
    st.session_state.pop("token", None)
    st.session_state.pop("selected_job_id", None)
    st.session_state.pop("selected_library_id", None)
    st.session_state.pop("selected_activity_id", None)
    st.session_state["hemist_page_selector"] = "Studio"


def _heading(kicker: str, title: str, description: str = "") -> None:
    st.markdown(f'<p class="eyebrow">{kicker}</p>', unsafe_allow_html=True)
    st.markdown(f'<h1 class="page-heading">{title}</h1>', unsafe_allow_html=True)
    if description:
        st.markdown(f'<p class="page-deck">{description}</p>', unsafe_allow_html=True)


def _panel_label(text: str) -> None:
    st.markdown(f'<p class="panel-label">{text}</p>', unsafe_allow_html=True)


def _main_brand() -> None:
    """Keep Hemist's own identity visible in the main workspace, not only the sidebar."""
    st.markdown(
        f'''<div class="hemist-main-brand">
          <img src="{LOGO_URL}" alt="Hemist H monogram and ocean lines">
          <div><div class="hemist-wordmark">HEMIST</div><div class="hemist-byline">A SKEL LABS PRODUCT</div></div>
        </div>''',
        unsafe_allow_html=True,
    )


def show_login() -> None:
    """Render the branded sign-in screen; user provisioning stays deployment-managed."""
    left, right = st.columns([1.12, 0.88], gap="large")
    with left:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:14px;margin:2rem 0 5rem">
              <img class="hemist-brand-mark" src="{LOGO_URL}" alt="Hemist H monogram and ocean lines" style="width:48px;height:48px;object-fit:contain">
              <div><div class="hemist-wordmark">HEMIST</div><div class="hemist-byline">A SKEL LABS PRODUCT</div></div>
            </div>
            <p class="eyebrow">YOUR WRITING STUDIO</p>
            <h1 style="max-width:700px">A sharper way to write like yourself.</h1>
            <p class="page-deck">Grounded research. Your point of view. A draft you can review before it goes anywhere.</p>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown("<div style='height:2.5rem'></div>", unsafe_allow_html=True)
        _panel_label("Local workspace")
        st.markdown("## Sign in to Hemist")
        with st.form("hemist_login_form"):
            username = st.text_input("Username", autocomplete="username")
            password = st.text_input("Password", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if submitted:
            if not username.strip() or not password:
                st.error("Enter your username and password.")
            else:
                try:
                    response = requests.post(
                        AUTH_URL,
                        json={"username": username.strip(), "password": password},
                        timeout=15,
                    )
                    if response.ok:
                        token = response.json().get("access_token")
                        if not token:
                            st.error("The sign-in service did not return an access token.")
                        else:
                            st.session_state["token"] = token
                            st.session_state["hemist_page_selector"] = "Studio"
                            st.rerun()
                    else:
                        st.error("Sign-in failed. Check your credentials and try again.")
                except requests.RequestException as exc:
                    st.error(f"Could not reach the local sign-in service: {exc}")
        st.caption("Account access is managed by your local deployment.")


def show_sidebar(profile: Optional[Dict[str, Any]]) -> str:
    with st.sidebar:
        st.markdown(
            f"""
            <div class="hemist-brand">
              <img class="hemist-brand-mark" src="{LOGO_URL}" alt="Hemist H monogram and ocean lines">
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
        st.markdown("<div style='height:1.2rem'></div>", unsafe_allow_html=True)
        identity = (profile or {}).get("identity", {})
        display_name = identity.get("name", "Your workspace")
        st.markdown('<p class="panel-label">Signed in</p>', unsafe_allow_html=True)
        st.markdown(f"**{display_name}**")
        st.button("Sign out", key="hemist_sign_out", use_container_width=True, on_click=_logout)
    return page


def _job_status(job: Dict[str, Any]) -> str:
    return str(job.get("status", "unknown")).replace("_", " ").title()


def _job_actions(job: Dict[str, Any], prefix: str) -> None:
    job_id = job.get("id")
    status = job.get("status")
    action: Optional[Tuple[str, str]] = None
    if status in ACTIVE_STATUSES or status == "waiting_approval":
        if status == "waiting_approval":
            if st.button("Approve this draft", key=f"{prefix}-approve-{job_id}"):
                action = ("POST", f"/content-jobs/{job_id}/approve")
        else:
            if st.button("Cancel job", key=f"{prefix}-cancel-{job_id}"):
                action = ("POST", f"/content-jobs/{job_id}/cancel")
    elif status in {"failed", "cancelled"}:
        if st.button("Retry job", key=f"{prefix}-retry-{job_id}"):
            action = ("POST", f"/content-jobs/{job_id}/retry")
    if action:
        _, error, _ = api_request(action[0], action[1])
        if error:
            st.error(error)
        else:
            st.success("Job updated.")
            st.rerun()


def _job_steps(job_id: str) -> List[Dict[str, Any]]:
    data, error, _ = api_request("GET", f"/content-jobs/{job_id}/steps")
    if error:
        return []
    return data if isinstance(data, list) else []


def _job_artifacts(job_id: str) -> List[Dict[str, Any]]:
    data, error, _ = api_request("GET", f"/content-jobs/{job_id}/artifacts")
    if error:
        return []
    return data if isinstance(data, list) else []


def _render_artifacts(job_id: str, artifacts: List[Dict[str, Any]], prefix: str) -> None:
    artifacts = [a for a in artifacts if a.get("artifact_type") not in MEDIA_TYPES]
    if not artifacts:
        st.info("The job is complete, but no downloadable artifact is available yet.")
        return
    for index, artifact in enumerate(artifacts):
        content = str(artifact.get("content", ""))
        artifact_type = str(artifact.get("artifact_type", "draft")).replace("_", " ").title()
        metadata = artifact.get("metadata") or {}
        review = metadata.get("evidence_review") or {}
        research = metadata.get("research") or {}
        if research:
            st.caption(f"Research: {research.get('sources_count', '—')} source pages · {research.get('insights_count', '—')} findings")
        if review:
            review_status = str(review.get("verification_status", "unavailable")).replace("_", " ").title()
            score = review.get("accuracy_score")
            if review_status == "Source Checked":
                st.success(f"Automated source review: {review_status} · {float(score):.0%} paragraph support. Review citations before publishing.")
            else:
                st.warning(f"Automated source review: {review_status} · {len(review.get('issues', []))} passages need your attention.")
        _panel_label(artifact_type)
        st.markdown(content)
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


def _feedback_form(job: Dict[str, Any], prefix: str) -> None:
    job_id = str(job.get("id", ""))
    with st.form(f"{prefix}-feedback-form-{job_id}"):
        _panel_label("Teach the next draft")
        signal = st.selectbox(
            "What should Hemist learn from this draft?",
            FEEDBACK_SIGNALS,
            key=f"{prefix}-feedback-signal-{job_id}",
        )
        value = st.slider(
            "How well did it do?",
            min_value=-1.0,
            max_value=1.0,
            value=0.0,
            step=0.1,
            help="-1 means poor, 0 means neutral, and 1 means strong.",
            key=f"{prefix}-feedback-value-{job_id}",
        )
        comment = st.text_area(
            "What should change next time?",
            key=f"{prefix}-feedback-comment-{job_id}",
            height=100,
        )
        submitted = st.form_submit_button("Save feedback")
    if submitted:
        payload = {
            "job_id": job_id,
            "source": "author",
            "signal": signal,
            "value": value,
            "comment": comment.strip() or None,
        }
        _, error, _ = api_request("POST", f"/content-jobs/{job_id}/feedback", json=payload)
        if error:
            st.error(error)
        else:
            st.success("Feedback saved as evidence for future evaluation.")


def _audit(job_id: str, prefix: str) -> None:
    audit, error, _ = api_request("GET", f"/content-jobs/{job_id}/audit")
    if error or not audit:
        return
    with st.expander("Decision history", expanded=False):
        for event in audit:
            timestamp = event.get("created_at", "")
            st.markdown(f"**{event.get('event_type', 'event')}** · {event.get('actor', 'system')} · {timestamp}")
            details = event.get("details")
            if details:
                st.caption(str(details))


def _api_bytes(path: str) -> Optional[bytes]:
    """Fetch a binary API response (images, zip) with the session token."""
    try:
        response = requests.get(f"{API_BASE_URL}/{path.lstrip('/')}", headers=get_headers(), timeout=30)
    except requests.RequestException:
        return None
    return response.content if response.ok else None


def _media_panel(job_id: str, artifacts: List[Dict[str, Any]], prefix: str) -> None:
    covers = [a for a in artifacts if a.get("artifact_type") == "cover_image"]
    stock = [a for a in artifacts if a.get("artifact_type") == "stock_image"]
    _panel_label("Images")
    for cover in covers:
        image = _api_bytes(f"/content-jobs/{job_id}/media/{cover['id']}")
        if image:
            kind = (cover.get("metadata") or {}).get("kind", "branded").replace("_", " ")
            st.image(image, caption=f"Cover · {kind}", use_column_width=True)
    if stock:
        columns = st.columns(len(stock))
        for column, item in zip(columns, stock):
            meta = item.get("metadata") or {}
            with column:
                st.image(meta.get("thumbnail") or item.get("content"), use_column_width=True)
                st.caption(f"Stock {meta.get('index')} · {meta.get('attribution', '')}")
    with st.form(f"{prefix}-media-{job_id}"):
        query = st.text_input(
            "Find stock images (Openverse, commercial-use licences)",
            placeholder="e.g. data center servers",
            help="Use concrete visual keywords. Leave empty to only rebuild the branded cover.",
        )
        if st.form_submit_button("Update images"):
            data, error, _ = api_request("POST", f"/content-jobs/{job_id}/media", json={"image_query": query})
            if error:
                st.error(error)
            else:
                st.success(f"Images updated: {data.get('stock_images', 0)} stock candidates found.")
                st.rerun()


def _export_panel(job_id: str, prefix: str) -> None:
    key = f"{prefix}-bundle-{job_id}"
    if st.button("Prepare export bundle", key=f"{key}-prepare"):
        st.session_state[key] = _api_bytes(f"/content-jobs/{job_id}/export")
        if not st.session_state[key]:
            st.error("The export bundle could not be prepared.")
    if st.session_state.get(key):
        st.download_button(
            "Download bundle (Markdown, HTML, LinkedIn text, images)",
            data=st.session_state[key],
            file_name=f"hemist-{job_id[:8]}.zip",
            mime="application/zip",
            key=f"{key}-download",
        )


def _cover_label(cover: str) -> str:
    if cover.startswith("stock:"):
        return f"Stock image {cover.split(':', 1)[1]}"
    return {"branded": "Branded header", "none": "No image"}.get(cover, cover)


def _publish_panel(job: Dict[str, Any], artifacts: List[Dict[str, Any]], prefix: str) -> None:
    job_id = str(job.get("id", ""))
    _panel_label("Publish")
    stock_indexes = [(a.get("metadata") or {}).get("index") for a in artifacts if a.get("artifact_type") == "stock_image"]
    cover_options = ["branded"] + [f"stock:{i}" for i in stock_indexes if i] + ["none"]
    with st.form(f"{prefix}-publish-{job_id}"):
        destination = st.selectbox("Destination", ["medium", "linkedin"],
                                   format_func=lambda d: {"medium": "Medium", "linkedin": "LinkedIn"}[d])
        cover = st.selectbox("Cover image", cover_options,
                             format_func=_cover_label)
        medium_status = st.selectbox("Medium visibility", ["draft", "unlisted", "public"],
                                     help="Medium only. Draft is safest: review it on Medium before it goes live.")
        tags = st.text_input("Medium tags (up to 5, comma separated)")
        confirm_public = st.checkbox("LinkedIn only: I understand this posts publicly right away (LinkedIn has no drafts).")
        submitted = st.form_submit_button("Queue publication")
    if submitted:
        if destination == "linkedin" and not confirm_public:
            st.error("Tick the LinkedIn confirmation to post publicly.")
        else:
            payload = {
                "destination": destination,
                "idempotency_key": f"publish:{uuid.uuid4()}",
                "publish_status": "public" if destination == "linkedin" else medium_status,
                "cover": cover,
                "tags": [t.strip() for t in tags.split(",") if t.strip()][:5] if destination == "medium" else [],
            }
            _, error, _ = api_request("POST", f"/content-jobs/{job_id}/publish", json=payload)
            if error:
                st.error(error)
            else:
                st.success("Queued. The publisher worker will post it shortly; refresh to see the result.")
    publications, error, _ = api_request("GET", f"/content-jobs/{job_id}/publications")
    for item in publications or []:
        line = f"**{item['destination'].title()}** · {item['status']} · attempt {item['attempts']}"
        if item.get("url"):
            line += f" · [open]({item['url']})"
        st.markdown(line)
        if item.get("error"):
            st.caption(f"Error: {item['error'][:300]}")


def _show_job_detail(job: Dict[str, Any], prefix: str, *, feedback: bool = True) -> None:
    job_id = str(job.get("id", ""))
    st.markdown("---")
    _panel_label("Selected work")
    st.subheader(_topic(job))
    st.caption(f"{_job_status(job)} · {job.get('created_at') or 'Date unavailable'} · ID {job_id[:8]}")
    _job_actions(job, prefix)
    status = job.get("status")
    steps = _job_steps(job_id)
    if steps:
        with st.expander("Generation progress", expanded=status not in {"completed", "failed", "cancelled"}):
            for step in steps:
                state = str(step.get("status", "unknown")).replace("_", " ").title()
                st.markdown(f"**{step.get('step_name', 'Step')}** · {state}")
                if step.get("error"):
                    st.error(step["error"])
    if status in {"completed", "waiting_approval"}:
        artifacts = _job_artifacts(job_id)
        _media_panel(job_id, artifacts, prefix)
        _render_artifacts(job_id, artifacts, prefix)
        _export_panel(job_id, prefix)
        if status == "completed":
            _publish_panel(job, artifacts, prefix)
        if feedback and status == "completed":
            with st.expander("Leave feedback for the next draft", expanded=False):
                _feedback_form(job, prefix)
    elif status in ACTIVE_STATUSES:
        st.info("Hemist is working on this draft. Refresh Activity to see the latest step.")
    elif status == "failed":
        st.error("This job failed. Review its generation progress, then retry if appropriate.")
    _audit(job_id, prefix)


def show_studio(workflows: List[Dict[str, Any]], profile: Optional[Dict[str, Any]]) -> None:
    _heading("Writing studio", "Make your next idea unmistakably yours.", "Start with a clear point of view. Hemist uses your saved voice profile to prepare a draft you can review before using.")
    jobs = _content_jobs(workflows)
    main, aside = st.columns([1.8, 1], gap="large")
    with main:
        _panel_label("01 / New draft")
        st.subheader("Start with the idea")
        content_format = st.selectbox(
            "Format", list(FORMAT_OPTIONS), format_func=lambda key: FORMAT_OPTIONS[key][0],
            key="hemist_content_format",
        )
        with st.form("hemist_content_job_form", clear_on_submit=False):
            topic = st.text_area(
                "Topic",
                placeholder="What do you want to write about?",
                height=115,
                help="Be specific enough to establish a clear point of view.",
                key="hemist_topic_input",
            )
            control_a, control_b = st.columns(2)
            with control_a:
                target_length = st.number_input(
                    "Target length (words)", min_value=100, max_value=10000,
                    value=FORMAT_OPTIONS[content_format][1], step=50,
                    key=f"hemist_target_length_{content_format}",
                )
            with control_b:
                writing_style = st.selectbox(
                    "Writing style", ["professional", "conversational", "academic"],
                    key="hemist_writing_style",
                )
            submitted = st.form_submit_button("Generate draft", use_container_width=True)
        if submitted:
            if len(topic.strip()) < 3:
                st.error("Add a little more detail so Hemist knows what to research.")
            else:
                request_key = f"hemist:{uuid.uuid4()}"
                data, error, _ = api_request(
                    "POST",
                    "/content-jobs",
                    json={
                        "topic": topic.strip(),
                        "content_format": content_format,
                        "target_length": int(target_length),
                        "writing_style": writing_style,
                        "idempotency_key": request_key,
                    },
                )
                if error:
                    st.error(error)
                else:
                    st.session_state["selected_job_id"] = data.get("id")
                    st.success("Your draft is in the queue. You can follow its progress below.")
                    st.rerun()
        st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)
        _panel_label("Recent work")
        st.subheader("Return to a draft")
        if not jobs:
            st.markdown(
                '<div class="soft-panel"><strong>No drafts yet</strong><br><span class="muted">Your generated work will appear here for review, copying, download, and feedback.</span></div>',
                unsafe_allow_html=True,
            )
        else:
            for job in jobs[:6]:
                columns = st.columns([4, 1.25])
                with columns[0]:
                    st.markdown(f"**{_topic(job)}**")
                    st.caption(f"{_job_status(job)} · {job.get('created_at') or ''}")
                with columns[1]:
                    if st.button("Open", key=f"studio-open-{job['id']}", use_container_width=True):
                        st.session_state["selected_job_id"] = job["id"]
                        st.rerun()
                st.markdown('<div class="job-row"></div>', unsafe_allow_html=True)
    with aside:
        _panel_label("Voice profile")
        identity = (profile or {}).get("identity", {})
        voice = (profile or {}).get("voice", {})
        st.markdown("### Your perspective stays in control.")
        st.write(
            f"Hemist writes for **{identity.get('name', 'you')}**"
            + (f" — {identity.get('headline')}." if identity.get("headline") else ".")
        )
        if voice.get("tone"):
            st.caption(voice["tone"])
        st.write("Your identity, audience, goals, voice rules, and samples stay editable.")
        st.button("Review voice profile", key="studio-edit-voice", use_container_width=True, on_click=_set_page, args=("Voice",))
        st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)
        _panel_label("Human review")
        st.write("Generated copy remains a draft until you review it. Your feedback is stored for the learning and evaluation loop.")
    selected_id = st.session_state.get("selected_job_id")
    selected = next((job for job in jobs if job.get("id") == selected_id), None)
    if selected:
        _show_job_detail(selected, "studio")


def show_voice() -> None:
    _heading("Your voice", "Keep the thinking yours.", "Give Hemist the professional context and writing rules it should carry into every draft. Facts and samples remain editable here.")
    profile = _profile()
    if profile is None:
        return
    identity = profile.get("identity", {})
    voice = profile.get("voice", {})
    with st.form("hemist_profile_form"):
        left, right = st.columns([1, 1], gap="large")
        with left:
            _panel_label("Identity")
            name = st.text_input("Name", identity.get("name", ""))
            headline = st.text_input("Professional headline", identity.get("headline", ""))
            summary = st.text_area("Professional summary", profile.get("professional_summary", ""), height=140)
            expertise = st.text_area("Areas of expertise · one per line", "\n".join(profile.get("expertise", [])), height=110)
        with right:
            _panel_label("Who you write for")
            audience = st.text_area("Target audience · one per line", "\n".join(profile.get("audience", [])), height=120)
            goals = st.text_area("Content goals · one per line", "\n".join(profile.get("content_goals", [])), height=120)
            pillars = st.text_area("Content pillars · one per line", "\n".join(profile.get("content_pillars", [])), height=120)
            _panel_label("Writing voice")
            tone = st.text_input("Voice description", voice.get("tone", ""))
            rules = st.text_area("Voice rules · one per line", "\n".join(voice.get("style_rules", [])), height=150)
            avoid = st.text_area("Avoid · one per line", "\n".join(voice.get("avoid", [])), height=110)
            samples = st.text_area("Writing samples · separate samples with a blank line", "\n\n".join(voice.get("sample_writing", [])), height=200)
        submitted = st.form_submit_button("Save voice profile")
    if submitted:
        payload = {
            "identity": {"name": name.strip(), "headline": headline.strip()},
            "professional_summary": summary.strip(),
            "expertise": [line.strip() for line in expertise.splitlines() if line.strip()],
            "audience": [line.strip() for line in audience.splitlines() if line.strip()],
            "content_goals": [line.strip() for line in goals.splitlines() if line.strip()],
            "content_pillars": [line.strip() for line in pillars.splitlines() if line.strip()],
            "voice": {
                "tone": tone.strip(),
                "style_rules": [line.strip() for line in rules.splitlines() if line.strip()],
                "avoid": [line.strip() for line in avoid.splitlines() if line.strip()],
                "sample_writing": [sample.strip() for sample in samples.split("\n\n") if sample.strip()],
            },
        }
        _, error, _ = api_request("PATCH", "/profile", json=payload)
        if error:
            st.error(error)
        else:
            st.success("Your voice profile is saved and will be snapshotted into new jobs.")


def show_library(jobs: List[Dict[str, Any]]) -> None:
    _heading("Library", "Your work, in one place.", "Open a finished draft, read the rendered version, copy the Markdown source, or download it for your next edit.")
    completed = [job for job in jobs if job.get("status") == "completed"]
    if not completed:
        st.markdown(
            '<div class="soft-panel"><strong>Your library is ready.</strong><br><span class="muted">Completed drafts will appear here with copy and Markdown download actions.</span></div>',
            unsafe_allow_html=True,
        )
        return
    for job in completed:
        columns = st.columns([4, 1.25])
        with columns[0]:
            st.markdown(f"**{_topic(job)}**")
            st.caption(f"Completed · {job.get('created_at') or ''}")
        with columns[1]:
            if st.button("Open draft", key=f"library-open-{job['id']}", use_container_width=True):
                st.session_state["selected_library_id"] = job["id"]
                st.rerun()
        st.markdown('<div class="job-row"></div>', unsafe_allow_html=True)
    selected_id = st.session_state.get("selected_library_id")
    selected = next((job for job in completed if job.get("id") == selected_id), None)
    if selected:
        st.markdown("---")
        st.subheader(_topic(selected))
        _render_artifacts(str(selected["id"]), _job_artifacts(str(selected["id"])), "library")
        with st.expander("Leave feedback for the next draft", expanded=False):
            _feedback_form(selected, "library")


def show_learning() -> None:
    _heading("Learning loop", "Feedback becomes evidence.", "Hemist records your review as a signal, proposes measured changes, and keeps promotion behind evaluation and an explicit admin action.")
    st.markdown(
        '<div class="soft-panel"><strong>How improvement works</strong><br><span class="muted">Your feedback is stored with the draft it refers to. The learning worker periodically checks recent feedback and can create a candidate policy. Candidate policies are not applied automatically: they need offline evaluation, then an administrator must promote a passing candidate.</span></div>',
        unsafe_allow_html=True,
    )
    feedback, feedback_error, _ = api_request("GET", "/learning/feedback?limit=100")
    if feedback_error:
        st.error(feedback_error)
        feedback = []
    feedback = feedback if isinstance(feedback, list) else []
    st.markdown("### Recent feedback")
    if not feedback:
        st.info("No feedback has been recorded yet. Open a completed draft and leave a quality, factuality, usefulness, citation, originality, or safety signal.")
    else:
        for item in feedback:
            columns = st.columns([2.2, 1, 1, 1.3])
            with columns[0]:
                st.markdown(f"**{item.get('topic') or item.get('job_name') or 'Content draft'}**")
                if item.get("comment"):
                    st.caption(item["comment"])
            with columns[1]:
                st.write(str(item.get("signal", "")).replace("_", " ").title())
            with columns[2]:
                st.write(f"{float(item.get('value', 0)):+.1f}")
            with columns[3]:
                st.caption(f"{item.get('source', 'author')} · {item.get('created_at', '')}")
            st.markdown('<div class="job-row"></div>', unsafe_allow_html=True)

    st.markdown("### Policy versions")
    policies, policy_error, policy_status = api_request("GET", "/learning/policies")
    if policy_status == 403:
        st.info("Policy review and promotion are available to an admin account. Feedback remains visible to workspace users.")
        return
    if policy_error:
        st.warning(f"Policy versions are unavailable: {policy_error}")
        return
    policies = policies if isinstance(policies, list) else []
    if not policies:
        st.info("No policy candidates yet. The worker waits for enough recent feedback before proposing a candidate.")
        return
    for policy in policies:
        policy_id = str(policy.get("id", ""))
        title = f"{policy.get('name', 'Content policy')} · v{policy.get('version', '?')} · {str(policy.get('status', 'unknown')).title()}"
        with st.expander(title, expanded=policy.get("status") == "candidate"):
            st.caption(f"Kind: {policy.get('kind', 'unknown')} · Created: {policy.get('created_at') or 'unknown'}")
            evaluations, eval_error, _ = api_request("GET", f"/learning/policies/{policy_id}/evaluations")
            evaluations = evaluations if isinstance(evaluations, list) else []
            if eval_error:
                st.warning(eval_error)
            elif evaluations:
                st.markdown("**Recorded evaluations**")
                for evaluation in evaluations:
                    st.write(f"{evaluation.get('dataset_name', 'dataset')} · {str(evaluation.get('passed', 'pending')).title()} · {evaluation.get('created_at', '')}")
                    if evaluation.get("scores"):
                        st.json(evaluation["scores"])
            if policy.get("status") == "candidate":
                with st.form(f"evaluate-policy-{policy_id}"):
                    st.caption("Enter measurements from a real offline regression run. Hemist records these scores; this screen does not run the evaluation dataset.")
                    dataset = st.text_input("Regression dataset name", key=f"dataset-{policy_id}", placeholder="e.g. rag-quality-regression-v2")
                    candidate_quality = st.number_input("Candidate quality score", 0.0, 1.0, 0.80, 0.01, key=f"candidate-quality-{policy_id}")
                    control_quality = st.number_input("Current policy quality score", 0.0, 1.0, 0.80, 0.01, key=f"control-quality-{policy_id}")
                    factuality = st.number_input("Candidate factuality score", 0.0, 1.0, 0.85, 0.01, key=f"factuality-{policy_id}")
                    safety_violations = st.number_input("Candidate safety violations", 0.0, 1.0, 0.0, 0.01, key=f"safety-{policy_id}")
                    evaluate = st.form_submit_button("Record evaluation")
                if evaluate:
                    if not dataset.strip():
                        st.error("Name the dataset used for this evaluation.")
                    else:
                        payload = {
                            "dataset_name": dataset.strip(),
                            "candidate_scores": {"quality": candidate_quality, "factuality": factuality, "safety_violations": safety_violations},
                            "control_scores": {"quality": control_quality},
                        }
                        result, error, _ = api_request("POST", f"/learning/policies/{policy_id}/evaluate", json=payload)
                        if error:
                            st.error(error)
                        elif result.get("passed"):
                            st.success("Evaluation passed. An admin can now explicitly promote this candidate.")
                            st.rerun()
                        else:
                            st.warning(f"Evaluation did not pass: {result.get('reason', 'review the recorded scores')}.")
                            st.rerun()
                can_promote = any(evaluation.get("passed") == "passed" for evaluation in evaluations)
                if can_promote and st.button("Promote passing candidate", key=f"promote-{policy_id}"):
                    result, error, _ = api_request("POST", f"/learning/policies/{policy_id}/promote")
                    if error:
                        st.error(error)
                    else:
                        st.success("The evaluated policy is now active.")
                        st.rerun()


def show_activity(workflows: List[Dict[str, Any]]) -> None:
    _heading("Activity", "See what Hemist is doing.", "Inspect live service state, background work, agent availability, and the decisions attached to each content job.")
    system, system_error, _ = api_request("GET", "/system/status")
    if system_error:
        st.error(system_error)
        system = {}
    components = (system or {}).get("components", {})
    top = st.columns(4)
    for column, label, value in zip(
        top,
        ["System", "Database", "Redis", "Workers"],
        [
            (system or {}).get("status", "unknown"),
            components.get("database", "unknown"),
            components.get("redis", "unknown"),
            components.get("workers", "unknown"),
        ],
    ):
        with column:
            st.metric(label, str(value).replace("_", " ").title())
    queue = components.get("queue_depth", {})
    if queue:
        st.caption("Queued and active work: " + " · ".join(f"{name.replace('_', ' ')} {count}" for name, count in queue.items()))

    st.markdown("### Agents")
    agents, agents_error, _ = api_request("GET", "/agents")
    if agents_error:
        st.error(agents_error)
    elif not agents:
        st.info("No agent records are available yet.")
    else:
        for agent in agents:
            columns = st.columns([2, 1, 1.2])
            columns[0].markdown(f"**{agent.get('name', 'Agent')}**")
            columns[1].write(agent.get("type", "agent"))
            columns[2].write(str(agent.get("status", "unknown")).replace("_", " ").title())
            st.markdown('<div class="job-row"></div>', unsafe_allow_html=True)

    st.markdown("### Workflow queue")
    if not workflows:
        st.info("No workflow activity to show.")
    content_job_ids = {item.get("id") for item in _content_jobs(workflows)}
    for job in workflows[:40]:
        workflow_input = job.get("input") or {}
        title = _topic(job) if isinstance(workflow_input, dict) and workflow_input.get("topic") else job.get("name", "Workflow")
        columns = st.columns([3, 1.25, 1.25])
        with columns[0]:
            st.markdown(f"**{title}**")
            st.caption(f"{_job_status(job)} · {job.get('created_at') or 'unknown'} · {str(job.get('id', ''))[:8]}")
        with columns[1]:
            if job.get("id") in content_job_ids:
                _job_actions(job, "activity")
        with columns[2]:
            if job.get("id") in content_job_ids:
                if st.button("Inspect", key=f"activity-inspect-{job['id']}", use_container_width=True):
                    st.session_state["selected_activity_id"] = job["id"]
                    st.rerun()
        st.markdown('<div class="job-row"></div>', unsafe_allow_html=True)
    selected_id = st.session_state.get("selected_activity_id")
    selected = next((job for job in workflows if job.get("id") == selected_id and job.get("id") in content_job_ids), None)
    if selected:
        workflow_input = selected.get("input") or {}
        if workflow_input:
            with st.expander("Input snapshot", expanded=False):
                st.json(workflow_input)
        _show_job_detail(selected, "activity-detail", feedback=False)


def show_profile() -> None:
    """Compatibility alias for the former profile page entry point."""
    show_voice()


def show_dashboard() -> None:
    """Compatibility alias for the former dashboard page entry point."""
    profile = _profile()
    show_studio(_workflows(), profile)


def main() -> None:
    apply_theme()
    if not st.session_state.get("token"):
        show_login()
        return
    profile = _profile()
    page = show_sidebar(profile)
    _main_brand()
    workflows = _workflows()
    if page == "Studio":
        show_studio(workflows, profile)
    elif page == "Voice":
        show_voice()
    elif page == "Library":
        show_library(_content_jobs(workflows))
    elif page == "Learning":
        show_learning()
    else:
        show_activity(workflows)


if __name__ == "__main__":
    main()
