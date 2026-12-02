# Hemist UI Design System

## Product and audience

Hemist is a personal-brand writing studio by SKEL Labs. It helps Haris Aamir plan and generate professional content in his voice, review copy, reuse artifacts, and improve future drafts from explicit author and audience feedback. The central job is turning an idea into reviewable, copyable writing while keeping the author in control.

## Product screens and hierarchy

- Studio: primary action to start a content draft, then recent work and a readable review state.
- Voice: identity, audience, goals, voice rules and source writing samples.
- Learning: authored quality, factuality, usefulness and citation feedback, with a clear explanation of how those signals are evaluated. Audience/performance signals are future inputs and must only appear as live data once connected.
- Library: finished drafts with a readable preview, one-click copy and Markdown download.
- Operations: agents, workflow status, retries, approvals, audit and system health, presented as secondary detail.

Keep the primary task visible. Place infrequent controls behind clearly named navigation or disclosure. Do not represent unimplemented performance analytics or model-training capabilities as live features.

## Brand tokens

- Warm paper: `#F2EFE8`
- Near-black ink: `#181817`
- Wine plum: `#6F355C`
- Muted stone: `#C8C1B6`
- Display face: Archivo (fallback: Arial Black / sans-serif)
- Body face: Inter (fallback: system sans-serif)
- Utility labels: IBM Plex Mono (fallback: ui-monospace)
- Use Hemist's own H-and-horizon monogram (`app/frontend/assets/hemist-mark.svg`) wherever the product mark appears. Its restrained maritime detail nods to Hemingway's literary association with the sea while keeping Hemist's identity original. Keep the SKEL Labs relationship in the byline, not by reusing the parent company's logo as Hemist's mark.
- Use wine plum for the primary action and a few deliberate emphasis marks. Use warm-paper text on plum for readable contrast. Keep surfaces flat, dividers fine, radius restrained, and whitespace generous.
- Avoid gradients, neon, glow, fake analytics, generic AI imagery, gratuitously rounded cards, device mockups, and invented status claims.

## Product UI and truthfulness

The signed-in primary screen is a writing workspace. It should foreground the existing topic, target length, writing style, and start-generation action; support review and copy/download of completed Markdown; and keep author feedback nearby. The Voice page maps to the existing editable brand profile. Activity includes actual job, workflow and agent states. Do not imply that third-party publishing or model training is automatic. Frame the learning loop as user feedback being captured for future evaluation, matching the current backend behavior.

## Interaction and accessibility

Use persistent visible labels, clear field grouping, concise helper text and unambiguous status labels. Make the most important next action obvious, show errors and success adjacent to the action, preserve copy and download actions on every finished draft, and keep secondary detail discoverable. Never rely on color alone for status. Keep interactive areas comfortable and maintain readable text contrast.

## Research basis

- The 2024 eye-tracking study [The Effects of Layout Order on Interface Complexity](https://pmc.ncbi.nlm.nih.gov/articles/PMC11435723/) found that a more ordered dashboard arrangement improved task performance in its experiments. Apply this as a clear visual sequence with the writing task as the core content and related status grouped consistently.
- Eye-tracking research on [website navigability](https://doi.org/10.1080/13614561003605179) found clearer information scent improved focus, confidence, efficiency, and effectiveness. Use literal labels such as Studio, Voice, Library, Learning, and Activity so navigation previews where each link leads.
- [W3C WAI forms guidance](https://www.w3.org/WAI/tutorials/forms/) recommends concise forms, persistent labels, grouping, actionable error/success feedback, and dividing long forms into logical steps. Keep the first writing action short and defer infrequent controls to secondary views.

These studies inform the hierarchy and labeling; they do not prove Hemist usability. The final implementation still needs review with Haris and real usage feedback.
