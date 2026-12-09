# Checklist review plugin

An Agent Plugins 1.0 package containing portable skills for checklist review,
draft PR creation and review publication, plus a Copilot-specific
read/search-only review agent. It contains no hooks, scripts, bundled MCP
servers or credentials. The caller supplies the target repository,
requirements, checklist and review evidence; none are included in the package.

## Workflow and prerequisites

- `/checklist-review` assesses a supplied change without publishing.
- `/create-draft-pr` proposes a draft PR and creates it through GitHub MCP
  only after explicit approval of its exact details.
- `/publish-checklist-review` obtains an independent read-only review and
  proposes a single GitHub review. Its exact body and inline comments require
  a separate explicit approval before publication.

The GitHub skills require an existing, trusted GitHub MCP connection with PR
read and review-write capabilities and an already-pushed branch. Configure
credentials outside the plugin and never paste tokens into chat or files.
Discover the actual tools and permissions in the host; stop if unavailable.
The plugin never commits, pushes or merges. Skill instructions and agent tool
lists are not a host-enforced permission boundary.

## Install and try

1. Inspect `plugin.json`, all three skills and the Copilot agent before
   installation. In VS Code, choose a Copilot session and use **Chat: Install
   Plugin from Source** with this plugin's directory. Review the host's trust
   prompt and organization policy.
2. Start a fresh session in a consumer workspace. Confirm the plugin is
   enabled and all three skills are listed. Invoke `/checklist-review` with
   a checklist, relevant requirements, exact base/head or snapshot, paths and
   available evidence. Alternatively, select the `checklist-reviewer` agent
   and provide the same inputs.
3. Check that the response assesses the supplied checklist and cites actual
   evidence. For an authorized remote demonstration, use the two GitHub
   skills in order and verify the draft PR and submitted inline review on
   GitHub. Do not invent a finding if no genuine line-anchored issue exists.
   Record the host/harness, consumer workspace, installation, discovery,
   invocation and outcome. Installation alone does not prove the workflow
   worked.

Other hosts' support for the Copilot-specific agent must not be assumed. No
live install or consumer demonstration is claimed by this README.
