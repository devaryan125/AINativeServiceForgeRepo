---
name: publish-pr-review
description: Publish an approved independent review as one GitHub pull request review.
disable-model-invocation: true
---

# Publish a pull request review

Use this skill only when explicitly invoked. Read and follow
`plugins/checklist-review/skills/publish-checklist-review/SKILL.md` as the
shared workflow, together with `pipeline/orchestration.md`. For ServiceForge,
invoke the existing independent `review-agent` with the committed C2
checklist, approved requirements and current evidence. It remains
read/search-only; the orchestrator performs separately approved GitHub writes.
Do not substitute the plugin's generic reviewer for the required pipeline role.
For a controlled run, preserve each actual GitHub readback and update the
delivery record with `python -m pipeline.controls delivery-record`. Do not
submit a review without its own explicit human approval.
