---
name: create-pr
description: Prepare and, with explicit approval, create a draft GitHub pull request for a reviewed change.
disable-model-invocation: true
---

# Create a draft pull request

Use this skill only when explicitly invoked. Read and follow
`plugins/checklist-review/skills/create-draft-pr/SKILL.md` as the shared
workflow, together with `pipeline/orchestration.md` and the applicable
ServiceForge requirements and review evidence. Invoking this skill does not
authorize PR creation, a commit, a push or a merge.
For a controlled run, record the exact approved proposal with
`python -m pipeline.controls delivery-authorize` before creating the PR, then
record actual GitHub readback with `delivery-record` as documented in the
orchestrator. Stop if the control or any required safety check fails.
