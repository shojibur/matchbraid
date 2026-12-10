# MatchBraid

**Build your advantage.**

MatchBraid is an early-stage esports intelligence and coaching platform concept. It aims to help coaches investigate match evidence and prepare reusable, data-grounded workflows. The product is not yet implemented; Phase 1 product, requirements, and design specifications are drafts awaiting owner approval.

## Product direction

League of Legends is the primary planned game, with VALORANT as a secondary planned game. Draft specifications describe planned workflows including:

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

This repository contains project instructions and documentation only. No application code or dependencies are present, and no framework has been selected. Phase 1 specifications are drafts and are not yet approved for implementation. GRID data has not been accessed or processed for this foundation.

- [`AGENTS.md`](AGENTS.md) and [`.junie/`](.junie/) define the project workflow and approved agent guidance.
- [`docs/PRODUCT.md`](docs/PRODUCT.md) describes the product direction, users, workflows, and MVP boundaries.
- [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md) defines draft functional/non-functional requirements, acceptance criteria, dependencies, and open decisions.
- [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) describes the reusable design system, component catalog, screen inventory, and interaction states.
- [`docs/DATA_GOVERNANCE.md`](docs/DATA_GOVERNANCE.md) documents data authorization, provenance, and GRID restrictions.
- [`docs/DATA_SPEC.md`](docs/DATA_SPEC.md) records preliminary, documentation-based GRID capabilities and the planned controlled validation process; it does not claim that metrics have been validated on match records.
- [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) describes a proposed analytical workflow, not an implemented system.
- [`AI_SHOWCASE.md`](AI_SHOWCASE.md) records verified JetBrains-assisted work and development evidence.

## Data and licensing

No license has been selected or added for original MatchBraid application code; therefore, the code is not yet published under an open-source license. Any future license for MatchBraid code will apply only to original project work and will not grant rights to GRID data or other third-party intellectual property.

The official [GRID starter repository](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) and its contents are proprietary, all rights reserved, and not open source or open data. Its [GRID Data License](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md) permits limited use for the hackathon project and narrowly scoped judge demonstrations and submission excerpts, subject to its terms and expiration. It does not authorize general redistribution or commercial use. See [`docs/DATA_GOVERNANCE.md`](docs/DATA_GOVERNANCE.md) for the verified terms and MatchBraid's stricter handling policy. GRID data has not been accessed for this repository foundation.

Ignore rules are not security boundaries. Keep credentials and restricted data out of the repository, prompts, and logs regardless of `.gitignore` or `.aiignore` behavior.