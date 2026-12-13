# MatchBraid

**Build your advantage.**

MatchBraid is a local-first esports coaching workspace. It turns synthetic match and draft records into reviewable analytical workspaces, decision drills, strategies, and Coach Briefs — with or without AI.

The implementation is complete for the requested synthetic product scope: **17 analytical metrics, 19 predefined workspaces, a visual workspace builder, a Fearless Draft Lab, Decision Drills, a Strategy Playbook, and connected match preparation for League of Legends and VALORANT**. Real GRID and real-metadata activation remain disabled.

## Product overview

- **Command Center:** choose a game, inspect source coverage, start from a predefined tool, or resume a saved workspace.
- **Analytical workspaces:** shared filters, charts, tables, spatial maps, Evidence DNA, Save Finding, and revisioned persistence.
- **Visual Braid Studio:** build or edit workspaces without AI; optional structured generation uses only the public capability manifest and sanitized configuration.
- **League of Legends:** pick/ban counts, metadata-observed champion usage, player pools, team compositions, opponent/side/patch analysis, champion-pool overlap, and Fearless Draft scenarios/comparisons.
- **VALORANT:** map performance, agent usage/compositions, attack/defense rounds, opponent performance, round outcomes/trends, first eliminations, synthetic economy, ability-cast spatial analysis, and operator-related events.
- **Coach workflow:** match preparation sessions, evidence-backed findings, Decision Drills with server-enforced reveal order, Strategy Playbook, and printable Coach Briefs.
- **Integrations:** drills and strategies can be linked to workspaces and preparation; the demo seeds both games.

## Screenshots

All screenshots are captured from the running application using the fictional demo data.

| Command Center | VALORANT spatial analysis |
| --- | --- |
| ![Command Center](docs/screenshots/command-center-lol.png) | ![VALORANT spatial analysis](docs/screenshots/workspace-valorant-spatial.png) |
| Visual workspace builder | Decision Drills |
| ![Visual workspace builder](docs/screenshots/visual-builder.png) | ![Decision Drills](docs/screenshots/decision-drills.png) |
| Strategy Playbook | Coach Brief |
| ![Strategy Playbook](docs/screenshots/strategy-playbook.png) | ![Coach Brief](docs/screenshots/coach-brief.png) |

Additional captures: [VALORANT Command Center](docs/screenshots/command-center-valorant.png), [analytics](docs/screenshots/workspace-analytics.png), [Fearless Draft](docs/screenshots/workspace-fearless.png), [Studio prompts](docs/screenshots/studio-prompts.png), and [VALORANT Coach Brief](docs/screenshots/coach-brief-valorant.png).

## Quick start

### Local development

```bash
cd backend && uv sync --frozen
cd ../frontend && pnpm install --frozen-lockfile
```

Run the API and web app in separate terminals:

```bash
cd backend && uv run --frozen matchbraid-api
cd frontend && pnpm dev
```

Open `http://127.0.0.1:5173`. Or run the local container stack:

```bash
docker compose up -d --build --wait
# open http://127.0.0.1:8080
```

Local services bind to loopback only and have no authentication. Do not expose them directly to the internet.

### Fictional demonstration

The demo is explicit, non-destructive, and clearly labeled. It creates completed preparation, evidence findings, a Fearless comparison, a simulation-provider workspace, a spatial VALORANT review, a Decision Drill, a Strategy Playbook entry, and completed Coach Briefs for both games.

```bash
cd backend && uv run --frozen python -m matchbraid.demo
```

Stop the app first to avoid concurrent SQLite writes. Set `MATCHBRAID_APP_DB` to choose the database. The simulation-provider workspace is **not** live AI output; runtime AI stays disabled unless explicitly configured. The demo refuses to overwrite existing demo artifacts.

**Judge quick path:** open the Command Center, use **Start here**, open the saved demo workspaces, inspect Evidence DNA, run the drill before revealing, open the playbook strategy, and finish at the read-only Coach Brief.

## Production deployment

`compose.prod.yaml` uses the existing images behind Caddy with HTTPS and HTTP basic-auth gateway credentials. Only Caddy publishes ports; the application remains on an internal Docker network. The database uses a persistent volume and the environment is synthetic-only.

1. Copy `.env.production.example` to `.env.production` and set `DOMAIN`, `ACME_EMAIL`, `JUDGE_USERNAME`, and a generated `JUDGE_PASSWORD_HASH`:

   ```bash
   docker run --rm caddy:2-alpine caddy hash-password --plaintext 'a-long-random-password'
   ```

   Compose treats `$` specially: in `.env.production`, replace every `$` in the generated hash with `$$`. Keep the file private. `MATCHBRAID_AI_PROVIDER` defaults to `disabled`; an optional `MATCHBRAID_AI_API_KEY` is read only by the server.
2. Point the domain's DNS at the host and open ports 80/443. Start the stack:

   ```bash
docker compose --env-file .env.production -f compose.prod.yaml up -d --build --wait
   ```

3. Initialize or update the fictional demo once, then share the HTTPS URL and judge credentials:

   ```bash
docker compose --env-file .env.production -f compose.prod.yaml exec api \
     uv run --frozen python -m matchbraid.demo
   ```

4. Recover with `docker compose --env-file .env.production -f compose.prod.yaml restart` or `up -d --build`. Persistent state is in the `app-state` volume; back it up before destructive operations. Never run `down -v` unless deleting the demo data is intended.

The production image includes the pinned HTTP transport needed by the demo command. Runtime AI remains disabled unless `MATCHBRAID_AI_PROVIDER=openai` and a server-side key are explicitly configured. Live evaluation is an owner-authorized, separate command; see `docs/DEVELOPMENT.md`.

## Architecture

- **Frontend:** Vue 3, TypeScript, Vite, Tailwind, typed from generated OpenAPI contracts.
- **Backend:** FastAPI, Pydantic, SQLAlchemy, Alembic, and a parameterized DuckDB analytical boundary.
- **Persistence:** SQLite for workspaces, preparation, drills, and strategies; in-memory bounded Evidence DNA for analytical provenance.
- **Rendering:** one shared WorkspaceSpec renderer for analytical, draft, spatial, builder, and Studio previews.
- **AI boundary:** provider-neutral Studio service, strict structured-output validation, sanitized revision payloads, and server-side keys. Disabled by default; no retries, agents, SQL generation, or external tools.
- **Data boundary:** synthetic fixtures only. No event-feed reconstruction, real metadata activation, or restricted GRID data in Git, AI context, or containers.

## Data sources and limitations

- **League of Legends:** independently authored synthetic draft actions and roster assignments; public-rules-derived Fearless profiles and a fictional 80-champion catalog.
- **VALORANT:** independently authored synthetic map geometry, teams, players, agents, abilities, rounds, eliminations, economy values, cast snapshots, and operator-related events.
- **Real GRID metadata:** owner-gated tooling exists for validation, restricted review, source-bound attestation, and normalized export, but no owner attestation or real activation is present in this release.
- **Unavailable claims:** no real-team conclusions, win probabilities, causal synergy, player proficiency, purchase behavior, trajectories, landing/effect locations, continuous movement, or exact sightlines are inferred.
- **Visual assets:** supplied AI-generated decorative artwork is served from `frontend/public/assets/matchbraid/`, with interactive logo, team, portrait, icon, banner, empty-state, and badge assets extracted into `interactive/`. These are original synthetic branding/demo visuals, not official game art or analytical data. Twelve of 80 fictional Fearless champions and all five synthetic VALORANT agents have explicit portrait mappings; unmatched identities use initials or generic fallbacks, and only Aurora/Basalt team emblems match the synthetic LoL teams. Official Riot assets were not integrated: the available League policy requires compliance/registration and the VALORANT public-content catalog could not be verified at the supplied URL. Fictional champion IDs also lack an authorized identity mapping, and synthetic spatial coordinates are not aligned to real map art, so official portraits/maps would mislead. No Riot endorsement is claimed.
- **Third-party material:** no Riot/GRID map artwork, logos, or proprietary records are included. Third-party data and intellectual property are outside the application-code license.

See `docs/DATA_GOVERNANCE.md`, `docs/DATA_SPEC.md`, and `docs/METHODOLOGY.md` for provenance, eligibility, and limitations.

## JetBrains tools used

- **Junie:** repository inspection, specification, implementation, and verification work recorded in `AI_SHOWCASE.md`.
- **PyCharm Pro:** primary IDE; the IDE-generated `.idea/matchbraid@1.iml` and module registration are preserved.
- **JetBrains AI workflow evidence:** documented in `AI_SHOWCASE.md` and `docs/submission/JETBRAINS_CASE_STUDY.md`. No unverified Air workflow or productivity multiplier is claimed.

## Documentation and submission assets

- `docs/DEVELOPMENT.md` — development, test, and owner-authorized live-evaluation commands.
- `docs/METHODOLOGY.md` — concise analytical and AI methodology.
- `docs/submission/DEVPOST.md` — project description.
- `docs/submission/DEMO_SCRIPT.md` — three-minute demonstration script.
- `docs/submission/JETBRAINS_CASE_STUDY.md` — AI-powered development case study.
- `AI_SHOWCASE.md` — chronological, evidence-based engineering journal.

## License

An open-source application-code license is prepared for owner approval but has not been selected. Until then, no license is granted by default. Third-party data and intellectual property are not covered by any future application-code license; review `docs/DATA_GOVERNANCE.md` before any data use.

## Verification

Current release checks: backend **279 passed** with Ruff/format/mypy clean; discovery utility **83 passed**; frontend **67 passed** with typecheck/lint/build clean; Playwright **9 passed**; Docker Compose healthy at migration `0004`; production-style gateway configuration reviewed. No automated tests were added during release preparation.
