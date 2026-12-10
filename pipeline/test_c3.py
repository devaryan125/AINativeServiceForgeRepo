import json
from pathlib import Path
import subprocess
import unittest

from pipeline.controls import ROOT, WIRING_FILES


PLUGIN = ROOT / "plugins" / "checklist-review"
SKILLS = ("checklist-review", "create-draft-pr", "publish-checklist-review")


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError(f"Missing frontmatter: {path.name}")
    return parts[1], parts[2]


class C3PluginTest(unittest.TestCase):
    def test_inventory_contains_only_the_review_workflow(self):
        expected = {
            "plugin.json", "README.md", "AI-USE.md",
            "com.github.copilot/agents/checklist-reviewer.agent.md",
            *(f"skills/{name}/SKILL.md" for name in SKILLS),
        }
        files = {path.relative_to(PLUGIN).as_posix() for path in PLUGIN.rglob("*") if path.is_file()}
        self.assertEqual(expected, files)
        self.assertFalse(any(path.is_symlink() for path in PLUGIN.rglob("*")))
        manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual("https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", manifest["$schema"])
        self.assertTrue(manifest.get("name"))
        self.assertTrue(manifest.get("version"))

    def test_skills_are_explicit_and_workspace_wrappers_use_packaged_workflows(self):
        for name in SKILLS:
            path = PLUGIN / "skills" / name / "SKILL.md"
            metadata, instructions = frontmatter(path)
            self.assertIn(f"\nname: {name}\n", metadata)
            self.assertIn("\ndisable-model-invocation: true\n", metadata)
            self.assertTrue(instructions.strip())
            self.assertIn(path.relative_to(ROOT).as_posix(), WIRING_FILES)
        for wrapper, skill in (("create-pr", "create-draft-pr"),
                               ("publish-pr-review", "publish-checklist-review")):
            path = ROOT / ".github" / "skills" / wrapper / "SKILL.md"
            metadata, instructions = frontmatter(path)
            self.assertIn("\ndisable-model-invocation: true\n", metadata)
            self.assertIn(f"plugins/checklist-review/skills/{skill}/SKILL.md", instructions)
            self.assertIn(path.relative_to(ROOT).as_posix(), WIRING_FILES)

    def test_reviewer_is_read_only_and_plugin_contains_no_detected_secrets(self):
        agent = PLUGIN / "com.github.copilot" / "agents" / "checklist-reviewer.agent.md"
        metadata, _ = frontmatter(agent)
        self.assertIn("\ntools: ['read', 'search']\n", metadata)
        files = [path for path in PLUGIN.rglob("*") if path.is_file()]
        scan = (
            "import {readFileSync} from 'node:fs'; import {inspect} from "
            + json.dumps((ROOT / ".github" / "hooks" / "secrets-scan.mjs").as_uri()) + ";"
            "const result=inspect(JSON.parse(readFileSync(0,'utf8')));"
            "if(result.findings.length){console.error(result.findings.join(', '));process.exit(1);}"
        )
        event = {"toolName": "create", "toolArgs": {
            "content": [path.read_text(encoding="utf-8") for path in files]}}
        result = subprocess.run(
            ["node", "--input-type=module", "-e", scan], input=json.dumps(event),
            capture_output=True, text=True, encoding="utf-8", timeout=30, cwd=ROOT,
        )
        self.assertEqual(0, result.returncode, result.stderr)


if __name__ == "__main__":
    unittest.main()
