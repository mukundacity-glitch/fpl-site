# Cursor plugins for this repository

Marketplace: https://github.com/cursor/plugins

Install these plugins once in Cursor at **User** scope so they apply across all repositories:
- **Cursor Team Kit** (`cursor-team-kit`): CI diagnosis/repair, CI monitoring, smoke tests, compiler/type checks, and verification.
- **Thermos** (`thermos`): security/correctness and maintainability review.
- **Agent Compatibility** (`agent-compatibility`): repository startup, validation, and documentation reliability.

Install **CLI for Agents** (`cli-for-agent`) only for command-line tool work. In Cursor, open **Customize → Plugins / Marketplace**, search each exact plugin ID, choose **Install**, and select **User** scope. Cursor Agent also supports `/add-plugin <plugin-id>`.

The always-on rule at `.cursor/rules/workflow-quality.mdc` plus `AGENTS.md` defines how to use the plugins: inspect real failing logs, fix root causes one at a time, run repo-defined checks, review the diff, and verify actual GitHub checks.

**Important:** These are coding-agent tools, not GitHub Actions jobs; they do not run in the workflow runtime. GitHub Actions remains the source of truth. No tool can guarantee zero future failures. Report a fix as verified only after the actual checks pass.

Docs: https://cursor.com/docs/plugins
