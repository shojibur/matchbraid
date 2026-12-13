# MatchBraid

**Build your advantage.**

MatchBraid is a local-first coaching workspace that turns match and draft records into reviewable analysis, decision practice, reusable strategies, and a printable Coach Brief. It is designed for the moment a coach asks, “What should we review, why does it matter, and how do we turn it into a plan?”

## Inspiration

Esports review often splits evidence, draft planning, and staff discussion across disconnected tools. MatchBraid connects those steps while keeping provenance visible. It treats uncertainty as a first-class state: unavailable data, hypothetical branches, and coach-authored notes never masquerade as verified historical facts.

## What it does

- Builds analytical workspaces from 17 registered metrics across League of Legends and VALORANT.
- Provides a visual workspace builder and an optional AI-assisted Studio that produces the same typed workspace specification.
- Supports Fearless Draft scenario branches and comparisons without predicting effectiveness.
- Adds nine VALORANT workspaces, including spatial ability-cast and operator-event views using original synthetic map geometry.
- Saves findings with Evidence DNA, then reuses them in match preparation, Decision Drills, Strategy Playbook entries, and Coach Briefs.
- Enforces drill chronology on the server: a participant cannot see subsequent recorded synthetic events until a response is recorded.
- Runs entirely without runtime AI. The demo uses a labeled deterministic simulation provider, not live AI output.

## How we built it

The frontend is Vue 3, TypeScript, Vite, and Tailwind. The backend is FastAPI, Pydantic, SQLAlchemy, Alembic, and a parameterized DuckDB analytical boundary. A strict WorkspaceSpec is the contract between the registry, validator, renderer, persistence, Studio, and query execution. SQLite stores workspaces, preparation, drills, and strategies; Evidence DNA remains bounded in memory while saved findings retain immutable snapshots.

Both games use independently authored synthetic fixtures. VALORANT geometry and events are original; no Riot or GRID map artwork or records are included. Real GRID and real-metadata activation are disabled.

## Challenges

- Keeping analytical evidence, coach-authored plans, hypothetical branches, and synthetic outcomes visibly distinct.
- Making generated and hand-built workspaces pass through exactly the same validation and authorization path.
- Representing spatial events honestly: cast location is not landing/effect location; operator events do not reveal purchases or sightlines.
- Preserving performance and provenance while adding new metrics without creating separate analytics or rendering engines.

## What we learned

A narrow typed contract makes AI assistance much safer. The model can propose a workspace, but the registry, validator, and deterministic query layer decide what is allowed. For synthetic demonstrations, clear source labels and explicit exclusions are as important as the charts themselves.

## What's next

Release hardening focuses on the reproducible HTTPS/basic-auth judge deployment, owner-authorized live Studio evaluation, and the owner-reviewed license choice. Real metadata activation remains blocked pending genuine owner review, reconciliation, and source-bound attestation. No real-data conclusions are claimed.

## Built with

Vue 3, TypeScript, FastAPI, Pydantic, DuckDB, SQLite, SQLAlchemy, Alembic, Tailwind CSS, Docker, Caddy, Playwright, pytest, Ruff, mypy, Junie, and PyCharm Pro.
