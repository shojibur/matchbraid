# MatchBraid

**Build your advantage.**

MatchBraid is an early-stage concept for an esports intelligence and coaching platform. It aims to help coaches investigate match evidence and prepare reusable, data-grounded workflows. The product is not yet implemented, and detailed product requirements remain pending approval.

## Product direction

League of Legends is the primary planned game, with VALORANT as a secondary planned game. Potential workflows described for future specification include:

- **League of Legends:** opponent draft tendencies and champion pools, Fearless Draft scenario planning, supporting macro/objective context, and reusable coaching workspaces.
- **VALORANT:** historical tactical scouting, operator tendencies, and analysis of ability cast locations.

These are plans, not implemented capabilities or validated findings. Evidence, limitations, and source provenance must remain inspectable. An ability cast location must not be presented as a final landing location without validation; unsupported predictions and counterfactual win probabilities must not be presented as fact.

## Engineering principles

- Use approved specifications as the source of product behavior; defer framework and contract decisions until requirements justify them.
- Favor shared, reusable components and configurable workflows over duplicate game-specific implementations.
- Keep game-specific rules and analytics separate from shared infrastructure.
- Use authorized, validated data and deterministic calculations for verified metrics; surface missing data, assumptions, and limitations.
- Test business logic, analytical calculations, invalid inputs, missing-data behavior, and reusable component contracts with synthetic public fixtures.

## Project status and guidance

This repository contains project instructions and documentation only. No application code, dependencies, approved detailed product specifications, or selected framework are present. GRID data has not been accessed or processed for this foundation.

- [`AGENTS.md`](AGENTS.md) and [`.junie/`](.junie/) define the project workflow and approved agent guidance.
- [`docs/DATA_GOVERNANCE.md`](docs/DATA_GOVERNANCE.md) documents data authorization, provenance, and GRID restrictions.
- [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) describes a proposed analytical workflow, not an implemented system.
- [`AI_SHOWCASE.md`](AI_SHOWCASE.md) records verified JetBrains-assisted work and development evidence.

## Data and licensing

The official [GRID starter repository](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) is a separate, proprietary source. Do not copy, commit, redistribute, publish, or commercially use its data. Any future data work requires approval and review of the current GRID README, agent instructions, and complete license; see [`docs/DATA_GOVERNANCE.md`](docs/DATA_GOVERNANCE.md). The MatchBraid project license has not been selected. No MatchBraid license would grant rights to GRID data or third-party assets.

Ignore rules are not security boundaries. Keep credentials and restricted data out of the repository, prompts, and logs regardless of `.gitignore` or `.aiignore` behavior.