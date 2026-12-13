# Install Git Hooks - Quick Start

⚠️ **REQUIRED:** You must install Git hooks to enforce pipeline contracts.

The hooks in `hooks/` directory are **NOT automatically active**. Git only uses hooks from `.git/hooks/`.

---

## Quick Install (Choose One)

### Option A: Symlink (Recommended)

**Stays in sync automatically when hooks are updated.**

```bash
# From repository root
ln -sf ../../hooks/pre-commit .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

### Option B: Configure Git

**Git uses hooks/ directly, no manual copy needed.**

```bash
git config core.hooksPath hooks
```

### Option C: Copy

**Must re-copy manually after hook updates.**

```bash
cp hooks/pre-commit .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

---

## Verify Installation

```bash
# Should show: "🔍 Validating pipeline deliverables..."
git commit --dry-run --allow-empty -m "test"
```

---

## What Gets Enforced

✅ Decision logs must include memory_store.json updates
✅ Completed runs must have PIPELINE-REPORT.md
✅ Reports must be generated (not manually created)
✅ Reports must include Retries column

---

## Need Help?

See detailed documentation: `hooks/README.md`
