# Hemist Production Target

## Objective

Hemist is an always-on content production system that researches a topic, drafts an article, edits and validates it, collects human and audience feedback, and improves future outputs through a governed learning loop.

The system must never silently rewrite its own production behavior. Learning produces candidate changes; evaluation and promotion gates decide what becomes active.

## Canonical workflow

```text
request/schedule
  -> durable content job
  -> research with source provenance
  -> outline
  -> draft
  -> editorial review
  -> factual/citation/quality validation
  -> human approval
  -> publication/export
  -> audience feedback collection
  -> evaluation dataset
  -> candidate prompt/policy/retrieval change
  -> offline evaluation
  -> canary/shadow test
  -> explicit promotion or automatic promotion under a defined threshold
```

## Learning strategy

We will not begin with online reinforcement learning on the production model. Audience signals are delayed, confounded, and easy to game; directly updating model behavior from them can amplify clickbait, factual errors, or popularity bias.

The first production learning loop uses four layers:

1. **Feedback capture**: store author review, editor decisions, audience metrics, corrections, publication outcomes, and model/tool traces with job and artifact IDs.
2. **Preference and quality labels**: convert feedback into typed labels such as factuality, usefulness, tone, originality, citation quality, retention, and conversion. Keep raw signals separate from derived scores.
3. **Candidate improvement**: generate new prompt versions, rubric weights, retrieval policies, source filters, model routing rules, and content templates. Do not mutate active configuration in place.
4. **Evaluation and promotion**: run candidates against a fixed regression set plus recent production examples, compare against the active version, and promote only when quality improves without violating safety, cost, latency, or factuality limits.

Later, when enough high-quality labels exist, supervised preference optimization or offline bandit learning can be considered. Online RL should be a final-stage experiment, not the default production feedback mechanism.

## Core entities

- `content_jobs`: durable user or scheduled requests
- `workflow_steps`: attempts, inputs, outputs, retries, and timings per step
- `artifacts`: drafts, final content, sources, edits, and published versions
- `feedback_events`: author, editor, audience, and external performance signals
- `evaluations`: rubric results, graders, model/version, and evidence
- `policy_versions`: prompts, rubrics, routing, retrieval, and safety rules
- `experiments`: candidate vs control assignments and outcomes
- `approvals`: human decisions before side effects or promotion
- `audit_events`: security, configuration, publishing, and learning history

## Production invariants

- Every job has an idempotency key and a durable status.
- Every external call has a timeout, bounded retry policy, and trace ID.
- Every side effect is idempotent or protected by an approval/outbox record.
- Every generated claim can be linked to source evidence or marked uncertain.
- Every learning change is versioned, evaluated, auditable, and reversible.
- Audience metrics never directly override factuality or safety gates.
- A worker restart must not lose a job or cause duplicate publication.

## Delivery tracks

1. Unify and type the agent workflow.
2. Add durable job and artifact persistence.
3. Add worker execution, retries, resume, cancellation, and scheduling.
4. Add feedback, evaluation, policy versions, experiments, and promotion gates.
5. Add API, frontend, authentication, tenancy, audit, and approvals.
6. Add observability, cost controls, backups, deployment, load tests, and disaster recovery.
7. Add publishing adapters and continuous operation runbooks.

## Definition of production-ready

Hemist is not considered complete because it can generate one good article. It is complete when it can run continuously, recover from failures, explain each decision, preserve user control, learn from verified feedback, and roll back a bad change without data loss or silent behavior drift.
