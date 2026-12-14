# CodeMie Configuration for ServiceForge

This directory contains CodeMie-specific virtual assistant configurations.

## 🎯 Universal Trigger

**IMPORTANT**: This repository uses a standardized trigger that works across all AI platforms (Claude, Copilot, CodeMie, etc.)

When you say any of these phrases:
- **"develop this feature: <intent>"** (primary)
- "build this feature: <intent>"
- "implement this feature: <intent>"
- "create this feature: <intent>"
- "add this feature: <intent>"

The AI agent MUST follow the orchestration pipeline defined in `pipeline/orchestration.md`.

See [`../.ai-instructions.md`](../.ai-instructions.md) for the complete platform-agnostic specification.

## Entry Point for CodeMie

1. Read [`../AGENTS.md`](../AGENTS.md) first (tool-agnostic entry point)
2. Then read [`../pipeline/orchestration.md`](../pipeline/orchestration.md)
3. Use the virtual assistants defined here for role-specific behavior

## Virtual Assistants

The `.yaml` files in this directory define specialized CodeMie assistants:
- `api_developer.yaml` - Backend API development
- `codemie_coder.yaml` - General coding assistant
- `code_debugger.yaml` - Debugging assistance
- `code_documenter.yaml` - Documentation generation
- `code_reviewer.yaml` - Code review
- `code_security_auditor.yaml` - Security auditing
- `frontend_developer.yaml` - Frontend development
- `python_developer.yaml` - Python development

## Pipeline Integration

When the trigger phrase is detected, CodeMie should:
1. Act as the orchestrator (not implement code directly)
2. Delegate to appropriate stages (BA → Developer → Tester → Reviewer)
3. Use `python -m pipeline.controls` for stage management
4. Follow human approval gates (spec, design, completion)

## Key Files to Load

- `pipeline/orchestration.md` - Full orchestration specification
- `pipeline/rules/*.md` - Project-wide rules
- `pipeline/features/*.md` - Feature specifications
- `pipeline/decisions/*.md` - Decision logs
- `.claude/skills/*/SKILL.md` - Reusable skills (platform-agnostic)

---

**Note**: The trigger specification is universal. CodeMie follows the same orchestration pipeline as Claude, Copilot, and all other AI platforms.
