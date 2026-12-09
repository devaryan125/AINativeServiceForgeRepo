"""Parse named test outcomes emitted by the repository's existing runners."""

import json
import re
import xml.etree.ElementTree as ET


def named_cases(suite, output, reports=None):
    cases = {}

    def add(name, status):
        key = f"{suite}:{name}"
        if not name or status not in {"passed", "failed", "skipped"}:
            raise ValueError(f"Invalid named test result for {suite}")
        if key in cases and cases[key] != status:
            cases[key] = "failed"
        elif key in cases and status == "passed":
            raise ValueError(f"Ambiguous duplicate test ID: {key}")
        else:
            cases[key] = status

    if suite == "backend":
        for path in sorted(reports.glob("TEST-*.xml")):
            for case in ET.parse(path).getroot().iter("testcase"):
                status = ("failed" if case.find("failure") is not None or case.find("error") is not None
                          else "skipped" if case.find("skipped") is not None else "passed")
                add(f"{case.attrib['classname']}#{case.attrib['name']}", status)
    elif suite == "hook":
        for match in re.finditer(r"^(not ok|ok) \d+ - (.+?)(?: # (SKIP|TODO).*)?$", output, re.MULTILINE):
            add(match[2], "skipped" if match[3] else "passed" if match[1] == "ok" else "failed")
    elif suite == "mcp-live":
        if "MCP acceptance: passed" in output:
            add("read-only-dispatch-contract", "passed")
    else:
        for match in re.finditer(r"^PIPELINE_CASE (.+)$", output, re.MULTILINE):
            result = json.loads(match[1])
            add(result["id"], result["status"])
    if not cases:
        raise ValueError(f"No named test outcomes were produced by {suite}")
    return cases
