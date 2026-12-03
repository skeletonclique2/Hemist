"""Content formats Hemist can produce.

Each format defines the structure the writer is asked to follow and the
minimum checks a draft must pass before it is accepted. Keeping both in one
place means the prompt and the quality gate cannot drift apart.
"""

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass(frozen=True)
class FormatSpec:
    key: str
    label: str
    default_length: int
    # (purpose, share of target length) for each section the writer should cover.
    sections: List[tuple] = field(default_factory=list)
    guidance: str = ""
    min_words: int = 150
    min_headings: int = 2
    min_citations: int = 3


FORMATS: Dict[str, FormatSpec] = {
    "article": FormatSpec(
        key="article",
        label="article",
        default_length=1500,
        sections=[
            ("Open with the specific problem or development and why it matters now", 0.12),
            ("Explain what the evidence shows, with concrete source-backed details", 0.40),
            ("Analyse implications, trade-offs and where sources disagree", 0.30),
            ("Close with practical takeaways for the reader", 0.18),
        ],
        guidance=(
            "Write a researched explainer. Use a title line ('# ...'), then 3-5 topic-specific "
            "'## ' section headings. Every external fact carries an [S#] citation."
        ),
        min_words=150,
        min_headings=3,
        min_citations=3,
    ),
    "essay": FormatSpec(
        key="essay",
        label="essay",
        default_length=1400,
        sections=[
            ("State a clear, arguable thesis in the opening paragraph", 0.12),
            ("Build the argument with source-backed evidence", 0.40),
            ("Engage the strongest counterargument honestly", 0.25),
            ("Conclude by restating the thesis in light of the evidence", 0.23),
        ],
        guidance=(
            "Write a thesis-led essay in the author's voice. Use a title line ('# ...') and at most "
            "2-4 '## ' headings; favour flowing paragraphs over lists. Argument and interpretation "
            "are clearly framed as the author's view; external facts carry [S#] citations."
        ),
        min_words=150,
        min_headings=2,
        min_citations=3,
    ),
    "linkedin_post": FormatSpec(
        key="linkedin_post",
        label="LinkedIn post",
        default_length=250,
        sections=[
            ("A one or two line hook that states a specific, non-obvious point", 0.15),
            ("Two to four short paragraphs of evidence and interpretation", 0.65),
            ("A closing takeaway or question for the reader", 0.20),
        ],
        guidance=(
            "Write a LinkedIn post of 150-300 words. Start with a title line ('# ...') used only as "
            "the internal headline; the body has no other headings, no hashtag walls, short paragraphs, "
            "and [S#] citations after factual claims."
        ),
        min_words=100,
        min_headings=1,
        min_citations=2,
    ),
    "newsletter": FormatSpec(
        key="newsletter",
        label="newsletter issue",
        default_length=900,
        sections=[
            ("A short intro framing this issue's theme", 0.15),
            ("Three to five items, each with a '## ' heading, a cited summary and why it matters", 0.70),
            ("A one paragraph takeaway", 0.15),
        ],
        guidance=(
            "Write a newsletter issue. Use a title line ('# ...'), then one '## ' heading per item "
            "(3-5 items). Each item is 2-4 sentences with [S#] citations and a 'why it matters' line."
        ),
        min_words=150,
        min_headings=4,
        min_citations=3,
    ),
}

DEFAULT_FORMAT = "article"


def get_format(key: str) -> FormatSpec:
    """Return the spec for a format key, falling back to the default article."""
    return FORMATS.get(key or DEFAULT_FORMAT, FORMATS[DEFAULT_FORMAT])
