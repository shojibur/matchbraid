# Junie Playbook

## Guideline discovery

Use the shared root `AGENTS.md` for project-wide instructions. Junie CLI combines it with this playbook and every `.junie/rules/*.md` file. Do not create `.junie/AGENTS.md`; the project intentionally keeps one shared root guideline file.

## Working in this repository

- Read the approved specification before making implementation changes. Ask before filling gaps or choosing frameworks, data sources, or product behavior.
- Inspect existing code and configuration before adding or replacing components.
- Keep changes focused, preserve provenance for analytical outputs, and add automated tests for implemented functionality.
- Do not include secrets, restricted datasets, or sensitive session history in prompts, generated artifacts, or commits.
- Treat `.aiignore` as a convenience for compatible tools, not as a security boundary; verify tool-specific context controls when using them.
- Summarize decisions, assumptions, validation results, and limitations when handing work back.

Add focused `.md` files under `.junie/rules/` only when durable, topic-specific instructions are needed.