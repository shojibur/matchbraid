# Security

- Never expose API keys, credentials, personal information, or restricted data in code, prompts, logs, screenshots, documentation, or commits.
- Keep restricted datasets outside agent-accessible project directories whenever possible; `.gitignore` and `.aiignore` are not security boundaries.
- Do not upload raw GRID data to external AI providers under MatchBraid policy. Any proposed exception requires explicit human approval and verification of provider data-handling terms.
- Do not enable unrestricted command execution or external access without approval.
- Review staged paths and scan for secrets, restricted data, and personal AI session history before any authorized commit.