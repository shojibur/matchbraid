# Junie Playbook

## Guideline discovery

Use the shared root `AGENTS.md` with `.junie/playbook.md` and every `.junie/rules/*.md` file. Junie's documented discovery order gives a root `.junie/AGENTS.md` precedence over these files, so do not create one unless the project owner explicitly approves changing this configuration.

## Working in this repository

For every implementation task:

1. Read relevant approved specifications and clarify ambiguities before implementation.
2. Inspect existing implementation, configuration, and conventions.
3. Identify reusable modules and components; avoid duplicate implementations.
4. Identify affected approved requirements.
5. Produce an implementation plan proportional to the task.
6. Implement the smallest coherent solution within scope.
7. Add or update automated tests for implemented functionality.
8. Run relevant validation commands and report exact outcomes.
9. Review correctness, security, and data integrity, including provenance and missing-data behavior where applicable.
10. Report changes, decisions, assumptions, test outcomes, and limitations; do not claim completion when requirements remain unmet or tests were not run.
11. Record meaningful, factual JetBrains-assisted engineering activities in `AI_SHOWCASE.md`.
12. Stop before committing or pushing unless explicitly authorized.

Do not expose credentials, restricted datasets, personal information, or sensitive session history in prompts, generated artifacts, logs, screenshots, or commits. `.aiignore` is a best-effort feature with tool- and version-specific support; it does not prevent terminal access, external-file reads, or provider-side processing.