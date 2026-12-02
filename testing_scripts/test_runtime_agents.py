"""Smoke tests for real agent execution without external model credentials."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.editor import EditorAgent
from app.agents.writer import WriterAgent


# Offline fixture: three readable sources, enough to pass the writer's evidence gate.
FIXTURE_SOURCES = [
    {
        "title": f"Fixture source {i}",
        "url": f"https://example.org/source-{i}",
        "content": (
            f"Fixture source {i} reports that clinical AI tools are being evaluated in hospital "
            "settings, with attention to diagnostic accuracy, workflow fit, and patient safety. "
            "Reviewers note that validation on local data remains necessary before deployment."
        ),
    }
    for i in (1, 2, 3)
]

# Stand-in for the model's draft: cited, structured, and free of template language.
FIXTURE_DRAFT = """# Clinical AI Moves From Pilots To Practice

## What The Evidence Shows

Hospitals are now testing clinical AI tools against real workflows rather than benchmarks alone [S1].
Evaluations focus on diagnostic accuracy, how well the tool fits into existing clinical routines,
and whether it introduces new patient safety risks that teams must manage carefully over time [S2].

## Why Local Validation Matters

A model that performs well in one hospital can underperform in another because patient populations,
equipment, and documentation habits differ from site to site in ways that are hard to predict [S3].
Reviewers therefore recommend validating on local data before any deployment decision is made [S1].
That step adds time and cost, but it is the main safeguard against silent performance drift.

## What Teams Should Do Next

Teams adopting these tools should define success measures up front, monitor results after launch,
and keep clinicians in the loop for decisions that carry risk to patients or to the institution [S2].
The practical lesson is that deployment is an ongoing evaluation, not a one-time purchase [S3].
Organizations that treat it that way are better placed to catch problems early and to build trust
with the clinicians and patients who depend on the results these systems produce every day.
"""


async def main() -> None:
    policy_writer = WriterAgent("policy-writer")
    policy_writer.active_policy = {"require_source_evidence": True, "rubric": {"factuality_weight": 0.5}}
    policy_prompt = policy_writer._create_content_generation_prompt(
        "AI in healthcare", {"target_length": 300, "sections": []},
        {"sources": [], "insights": []}, "professional"
    )
    assert "require_source_evidence" in policy_prompt

    # The writer must refuse to draft without enough readable sources.
    gated_result = await WriterAgent("gate-writer").execute({
        "topic": "AI in healthcare",
        "target_length": 300,
        "writing_style": "professional",
        "research_data": {"sources": [], "insights": []},
    })
    assert gated_result["status"] == "error", gated_result
    assert "fewer than 3" in gated_result["error"], gated_result

    # With sources present, the success path runs end to end; only the model call is stubbed.
    research_data = {"sources": FIXTURE_SOURCES, "insights": []}
    writer = WriterAgent("smoke-writer")

    async def fake_generate(*_args, **_kwargs) -> str:
        return FIXTURE_DRAFT

    writer._generate_initial_content = fake_generate
    writer_result = await writer.execute({
        "topic": "AI in healthcare",
        "target_length": 300,
        "writing_style": "professional",
        "research_data": research_data,
    })
    assert writer_result["status"] == "success", writer_result
    assert writer_result["content"]
    assert writer_result["citation_count"] == 3, writer_result

    editor_result = await EditorAgent("smoke-editor").execute({
        "topic": "AI in healthcare",
        "content": writer_result["content"],
        "research_data": research_data,
    })
    assert editor_result["status"] == "success", editor_result
    assert editor_result["edited_content"]
    # The editor must keep Markdown structure and citations intact.
    assert "## Why Local Validation Matters" in editor_result["edited_content"]
    assert "[S3]" in editor_result["edited_content"]
    print("runtime agent smoke test: PASS")


if __name__ == "__main__":
    asyncio.run(main())
