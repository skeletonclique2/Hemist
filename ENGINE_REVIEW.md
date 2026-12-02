# Hemist writing engine review

## Rating of the version in the supplied screenshots

**2.7 / 10 is a fair rating.** The reviewed run was not a researched article: it showed generic template text, no usable evidence trail, and a false sense of completion. The implementation explains why:

- Search failures could create fabricated search-result records with made-up URLs and dates.
- Research could report success with no readable source pages or useful findings.
- The writer could silently replace model failures with generic template prose.
- The article prompt received a few extracted insights and a source count, but not the retrieved source text needed to ground claims.
- The “quality” score rewarded length and section count; it did not check factual support or citation validity.
- The comprehensive editor collapsed Markdown whitespace, turning headings and paragraphs into one unreadable block.

## Changes made in this pass

- Wired the configured Search1API key into both the API and content-worker containers. Hemist now searches three distinct angles and requests page text with the results, following [Search1API's documented crawl-results field](https://docs.search1api.com/api-reference/endpoint/search).
- Kept DuckDuckGo/Wikipedia/ArXiv as live fallbacks. Removed fabricated search results and removed template prose as a successful writing fallback.
- Require at least three distinct readable source pages and evidence-cited findings before writing can proceed. If retrieval or model generation fails, the workflow fails visibly instead of publishing filler as success.
- Give the writer retrieved source text, dates when available, source URLs, and stable `[S1]` identifiers. Require topic-specific headings and inline citations; reject placeholder prose and invalid or missing citations.
- Add a source-grounding review that checks article paragraphs against the cited retrieved text, makes one evidence-focused revision pass when needed, and displays an automated review status with the draft. The review itself is explicitly not represented as a guarantee of truth.
- Preserve Markdown headings and paragraph breaks through the editing stage. Add cited source links to the final article so the author can inspect the material behind the draft.

## What a 9.5 rating should require

The number should come from observed outputs, not from the number of agents or prompts. Research on grounded generation emphasizes attribution and abstention, and long-form RAG evaluation still finds meaningful failures in grounding and citation accuracy ([Attribute or Abstain](https://aclanthology.org/2024.emnlp-main.463/), [GaRAGe](https://aclanthology.org/2025.findings-acl.875/), [ARES](https://arxiv.org/abs/2311.09476)).

Use this acceptance bar before calling Hemist a 9.5:

| Dimension | Weight | Release target |
|---|---:|---|
| Research coverage and source quality | 20% | At least 5 relevant, readable sources across 3+ domains for research-heavy topics; primary/official sources prioritized where available; date-sensitive claims include dates. |
| Claim support and citation accuracy | 25% | At least 95% of audited external factual claims supported by their cited source; no fabricated or unresolved citation IDs. |
| Topic-specific insight and argument | 15% | A clear thesis, useful implications, and meaningful counterpoints; no generic filler or outline-shaped prose. |
| Haris voice and originality | 15% | Blind author review says the draft sounds like Haris and does not imitate source phrasing. |
| Completeness and relevance | 10% | Answers the requested angle and intended audience without padding. |
| Readability and structure | 10% | Clean Markdown, natural section progression, and an editorially usable draft. |
| Product transparency | 5% | Research failures, verification limits, sources, and human-review state are visible. |

Score a representative set of at least 20 prompts, including current events, technical explainers, opinion pieces, contested topics, and topics where sources are sparse. Have Haris and at least two blind reviewers score drafts independently. Track the score by dimension, alongside actual citation-support precision, failed research runs, latency, and cost. A mean score below 9.5 or any fabricated-source event blocks the release claim.

## Current rating after code changes

**Not yet rated.** The pipeline now has substantially stronger source and failure handling, but this pass has not run a fresh live generation and blind evaluation. The 9.5 goal remains an acceptance target, not a result. The first live draft should be reviewed against the rubric above; its score and failure notes should become the next learning signals.
