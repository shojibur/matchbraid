# MatchBraid

MatchBraid is a generative esports intelligence and coaching platform being developed for the Cloud9 × JetBrains Sky's The Limit Hackathon 2026.

## Current status

This repository is at the Phase 0.1 foundation stage. It contains project guidance, repository hygiene rules, and an AI workflow journal; it does not yet contain application implementation or approved detailed product specifications. No framework has been selected, no dependencies have been installed, no GRID datasets have been downloaded, and this directory has not been initialized as a Git repository.

The existing `.idea` module and inspection-profile configuration have been preserved. Machine-specific workspace state is excluded from version control. No `.air` configuration existed when this foundation was prepared.

## Project guidance

- `AGENTS.md` contains shared, permanent project instructions.
- Junie CLI discovers the root `AGENTS.md` together with `.junie/playbook.md` and each `.junie/rules/*.md` file. `.junie/AGENTS.md` is intentionally not used.
- `AI_SHOWCASE.md` is the factual engineering journal for the optional Best AI-Powered Workflow Story bonus entry.
- `docs/` is reserved for approved specifications and project documentation; no specification has been supplied yet.

## Data handling

GRID data is optional under the published hackathon requirements. Do not download or commit GRID data, restricted data, or sensitive/reconstructable derived datasets without confirming authorization and approved handling requirements. Keep any authorized local raw or restricted data in the ignored data directories defined in `.gitignore`, and preserve provenance and calculation transparency for future analysis.

The `.aiignore` file helps compatible AI context tools avoid sensitive files and restricted data. Support varies by tool, and it is not an access-control boundary; do not place secrets or restricted data in a repository or prompt based only on these exclusions.

## Environment assessment

Read-only assessment recorded on 2026-12-10:

- macOS 26.2 on Apple M1 (`arm64`), running natively; approximately 5.8 GiB disk space was available on the project volume.
- Available tools: Python 3.13.5 (`python3`), pip 25.1.1 (`pip3`), uv 0.13.9, Node.js 26.13.1, npm 11.20.0, pnpm 11.22.0, Git 2.50.0, Docker 29.8.2, and Docker Compose 5.5.0.
- The `python` and `pip` command aliases were unavailable; use `python3` and `pip3` if suitable for future approved requirements.
- Docker CLI was installed, but its configured OrbStack daemon socket was unavailable during the assessment.
- No Git working tree or application dependency configuration was found during the assessment.

Recheck versions, available storage, and Docker engine connectivity when implementation requirements are approved; these are a point-in-time findings, not setup instructions.

## Hackathon readiness

Based on the published rules and submission specifics, remaining items include:

- Approve detailed product specifications and select the competition category.
- Decide which eligible JetBrains tool will be used in the project and document its actual contribution; the submission must demonstrate use of at least one JetBrains tool. GRID is optional.
- Build and validate the project, then provide a public source repository with run instructions and an open-source license file.
- Prepare the required project description and category methodology write-up, and a public YouTube demo video of no more than three minutes.
- If entering the Best AI-Powered Workflow Story bonus, provide a direct link to an actual workflow write-up or video. This repository's `AI_SHOWCASE.md` is intended to become that evidence only as real work is recorded.
- Confirm current deadlines and all rules on the official event pages before submitting. The rules page currently lists the submission period ending January 12, 2027 at 11:00 a.m. Pacific Time.

No category, framework, license, application behavior, or dataset access decision is made by this foundation.

## Official references

- [Hackathon home](https://cloud9.devpost.com/)
- [Official rules](https://cloud9.devpost.com/rules)
- [Submission specifics](https://cloud9.devpost.com/details/submission-specifics)
- [Junie guidelines and memory](https://junie.jetbrains.com/docs/guidelines-and-memory.html)