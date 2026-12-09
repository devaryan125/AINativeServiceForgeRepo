import { createHash } from "node:crypto";
import { appendFileSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const writeTools = new Set([
  "create",
  "edit",
  "apply_patch",
  "str_replace_editor",
  "replace_string_in_file",
  "multi_replace_string_in_file",
  "create_file",
  "insert_edit_into_file",
  "write_file",
  "Write",
  "Edit",
  "MultiEdit",
  "NotebookEdit"
]);
const secretPatterns = [
  ["private-key", /-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----/],
  ["github-token", /\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,})\b/],
  ["aws-access-key", /\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/],
  ["credential-assignment", /\b(?:api[_-]?key|client[_-]?secret|password|access[_-]?token)\b["']?\s*[:=]\s*["'][A-Za-z0-9/+_=.-]{16,}["']/i]
];

function contentStringsIn(value, key = "", result = []) {
  if (typeof value === "string") {
    if (!key || /content|text|patch|new.?str(?:ing)?|replacement|insert|snippet|code|body/i.test(key)) {
      result.push(value);
    }
  } else if (Array.isArray(value)) {
    value.forEach(item => contentStringsIn(item, key, result));
  } else if (value && typeof value === "object") {
    Object.entries(value).forEach(([childKey, item]) => contentStringsIn(item, childKey, result));
  }
  return result;
}

export function inspect(event) {
  const toolName = event.toolName;
  if (typeof toolName !== "string") {
    throw new Error("Missing Copilot toolName");
  }
  if (!writeTools.has(toolName)) {
    return { scanned: false, toolName, findings: [] };
  }

  const args = event.toolArgs;
  if (!args || !["object", "string"].includes(typeof args)) {
    throw new Error("Missing write arguments");
  }
  const strings = contentStringsIn(args);
  if (strings.length === 0) {
    throw new Error("Write has no inspectable string content");
  }

  return {
    scanned: true,
    toolName,
    argsSha256: createHash("sha256").update(JSON.stringify(args)).digest("hex"),
    findings: secretPatterns
      .filter(([, pattern]) => strings.some(text => pattern.test(text)))
      .map(([name]) => name)
  };
}

function main() {
  let result;
  try {
    result = inspect(JSON.parse(readFileSync(0, "utf8")));
    if (result.scanned) {
      const evidenceDir = process.env.C2_HOOK_EVIDENCE_DIR || resolve(root, ".c2-hook-evidence");
      mkdirSync(evidenceDir, { recursive: true });
      appendFileSync(resolve(evidenceDir, "events.jsonl"), JSON.stringify({
        timestamp: new Date().toISOString(),
        ...result,
        decision: result.findings.length > 0 ? "deny" : "no-objection"
      }) + "\n", { mode: 0o600 });
    }

    if (result.findings.length > 0) {
      process.stdout.write(JSON.stringify({
        permissionDecision: "deny",
        permissionDecisionReason: `Secrets scan blocked write: ${result.findings.join(", ")}`
      }));
      return;
    }
    process.stdout.write("{}");
  } catch {
    process.stderr.write("Secrets hook could not inspect or record this tool call.\n");
    process.stdout.write(JSON.stringify({
      permissionDecision: "deny",
      permissionDecisionReason: "Secrets hook inspection/evidence failure"
    }));
    process.exitCode = 1;
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main();
}
