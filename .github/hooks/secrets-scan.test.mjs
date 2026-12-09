import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { inspect } from "./secrets-scan.mjs";

const fakeToken = "ghp_" + "X".repeat(36);

test("detects fake tokens in create, edit, and patch content without returning values", () => {
  for (const [toolName, toolArgs] of [
    ["create", { filePath: "sample.txt", content: fakeToken }],
    ["edit", { filePath: "sample.txt", edits: [{ newString: fakeToken }] }],
    ["str_replace_editor", { path: "sample.txt", new_str: fakeToken }],
    ["apply_patch", { patch: "*** Begin Patch\n+" + fakeToken + "\n*** End Patch" }],
    ["apply_patch", "*** Begin Patch\n+" + fakeToken + "\n*** End Patch"]
  ]) {
    const result = inspect({ toolName, toolArgs });
    assert.deepEqual(result.findings, ["github-token"]);
    assert.ok(!JSON.stringify(result).includes(fakeToken));
  }
});

test("allows non-write tools and scans clean writes", () => {
  assert.equal(inspect({ toolName: "read_file", toolArgs: { path: "sample.txt" } }).scanned, false);
  assert.deepEqual(inspect({ toolName: "create", toolArgs: { content: "hello" } }).findings, []);
});

test("fails closed for malformed write calls", () => {
  assert.throws(() => inspect({ toolName: "create", toolArgs: {} }));
  assert.throws(() => inspect({ toolName: "create", toolArgs: { filePath: "sample.txt" } }));
  assert.throws(() => inspect({ toolName: "create", toolArgs: null }));
  assert.throws(() => inspect({ toolArgs: {} }));
});

test("hook records only metadata and returns a deny decision for a fake token", () => {
  const evidenceDir = mkdtempSync(join(tmpdir(), "serviceforge-c2-hook-"));
  const script = fileURLToPath(new URL("./secrets-scan.mjs", import.meta.url));
  try {
    const result = spawnSync(process.execPath, [script], {
      input: JSON.stringify({ toolName: "create", toolArgs: { content: fakeToken } }),
      encoding: "utf8",
      env: { ...process.env, C2_HOOK_EVIDENCE_DIR: evidenceDir }
    });
    assert.equal(result.status, 0);
    const decision = JSON.parse(result.stdout);
    assert.equal(decision.permissionDecision, "deny");
    assert.ok(!result.stdout.includes(fakeToken));

    const evidence = readFileSync(join(evidenceDir, "events.jsonl"), "utf8");
    assert.ok(evidence.includes('"decision":"deny"'));
    assert.ok(evidence.includes('"github-token"'));
    assert.ok(!evidence.includes(fakeToken));
  } finally {
    rmSync(evidenceDir, { recursive: true, force: true });
  }
});

test("hook command allows a clean canary and denies malformed input", () => {
  const evidenceDir = mkdtempSync(join(tmpdir(), "serviceforge-c2-canary-"));
  const script = fileURLToPath(new URL("./secrets-scan.mjs", import.meta.url));
  try {
    const options = { encoding: "utf8", env: { ...process.env, C2_HOOK_EVIDENCE_DIR: evidenceDir } };
    const allowed = spawnSync(process.execPath, [script], {
      ...options, input: JSON.stringify({ toolName: "create", toolArgs: { content: "clean canary" } })
    });
    assert.equal(allowed.status, 0);
    assert.deepEqual(JSON.parse(allowed.stdout), {});
    assert.ok(readFileSync(join(evidenceDir, "events.jsonl"), "utf8").includes('"decision":"no-objection"'));

    const malformed = spawnSync(process.execPath, [script], { ...options, input: "{" });
    assert.equal(malformed.status, 1);
    assert.equal(JSON.parse(malformed.stdout).permissionDecision, "deny");
    assert.ok(malformed.stderr.includes("could not inspect"));
  } finally {
    rmSync(evidenceDir, { recursive: true, force: true });
  }
});
