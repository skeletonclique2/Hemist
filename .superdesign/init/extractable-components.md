# Extractable components

No local HTML/React component files exist. The application is one Streamlit module and its Python functions cannot be extracted into the Superdesign Petite-Vue component library without fabricating a runtime boundary.

Reusable visual patterns identified in `app/frontend/streamlit_app.py`:

## HemistShell
- Source: `app/frontend/streamlit_app.py`
- Category: layout
- Description: Authentication-aware branded shell, primary navigation and main workspace.
- Extractable props: active page; display identity.
- Hardcoded: Hemist/SKEL Labs identity, brand colors, page labels.

## ContentComposer
- Source: `app/frontend/streamlit_app.py`
- Category: basic
- Description: Topic, target length, writing style and Generate draft action.
- Extractable props: current values and submit state.
- Hardcoded: product labels, style choices, brand treatment.

## ArtifactReview
- Source: `app/frontend/streamlit_app.py`
- Category: basic
- Description: Rendered Markdown, copyable Markdown source and download action.
- Extractable props: content, artifact id, filename and key prefix.

## FeedbackForm
- Source: `app/frontend/streamlit_app.py`
- Category: basic
- Description: Job-linked author score and comment sent to the feedback API.
- Extractable props: job id and key prefix.
