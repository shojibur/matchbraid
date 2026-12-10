# Data Governance

## Source and authorization

The official [GRID starter repository](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) is a separate, proprietary source for League of Legends and VALORANT event data and related metadata. Its README states that the data is licensed only for building a hackathon project during the hackathon, with no redistribution or commercial use. GRID's agent instructions additionally prohibit publishing/uploading or mirroring data and derived datasets outside the user's machine and disallow model-training pipelines that outlive the hackathon. The license ends with the authorized hackathon period; continued use afterward requires appropriate permission.

The GRID README attributes its event feeds to © GRID eSports GmbH and Riot Games, Inc.; supplementary data, indexes, and documentation to © 2026 Cloud9 Esports, Inc.; and the League of Legends and VALORANT marks to Riot Games. Match data is provided by GRID. Recheck the source README and applicable license before reproducing attribution or notices in a future product release.

**Access status:** No GRID data has been downloaded, cloned, or processed for this foundation. Direct retrieval of the complete official `LICENSE.md` was rate-limited; before any later data work, read the current README, AGENTS.md, and complete LICENSE.md from the official repository and ask for approval. This summary is not a substitute for the license.

## Separation and path configuration

Keep the GRID starter repository outside the MatchBraid checkout. Recommended sibling layout:

```text
hackathon/
├── matchbraid/
└── stl-hackathon-2026-grid-starter/
```

Use `STL_DATA_DIR` to reference the external repository, defaulting to `../stl-hackathon-2026-grid-starter`; `.env.example` documents this path without containing credentials. Do not clone or download the starter as part of this repository-foundation phase. Keep restricted files, processed extracts, caches, databases, and derived datasets outside agent-accessible directories where practical.

## Prohibited repository and AI handling

- Never commit GRID files, metadata/index copies, compressed or decompressed feeds, restricted CSV extracts, caches, local databases, or derived data containing or reconstructable from restricted data, including to a private repository.
- Do not redistribute, publish, mirror, upload, or expose GRID data or restricted derived datasets through APIs, downloads, logs, screenshots, documentation, prompts, or external services.
- Do not submit raw GRID data to external AI providers under MatchBraid's project policy. Use public documentation, original schemas, and synthetic fixtures for AI-assisted implementation. Process approved real data locally with deterministic application code.
- Any proposed exception requires explicit human approval and a check of the provider's data-handling terms as well as the current GRID license.
- Do not put credentials in this repository. `.gitignore` and `.aiignore` are helpful filters, not access controls; inspect staged paths and data provenance manually before every authorized commit.

## Future authorized data-processing workflow

Before processing data, obtain task approval, read the current official GRID README/AGENTS/LICENSE, and document the permitted purpose and time period. Then:

1. Use metadata indexes before opening event feeds; many questions can be answered from metadata alone.
2. Stream compressed feeds rather than decompressing entire collections or loading them into memory.
3. Handle partial event states correctly; missing fields in a partial state are not necessarily deletions. Account for explicit reversals, restarted sessions, and invalid sessions.
4. Use only validated records for outcome calculations, and preserve source references and reproducible calculation details.
5. Keep derived data, caches, temporary files, and local databases in ignored/external locations. Do not publish or commit them.
6. Document data limitations and avoid inferring unobserved values, fabricated results, or unsupported analytical claims.

The official agent instructions recommend checking validity flags/session metadata before counting results and identify the metadata indexes and compressed feed structure. Follow the source documentation for the exact schema and implementation details; do not copy it into this repository.

## Public tests and demonstrations

Use clearly synthetic fixtures for public automated tests. Keep them distinct from restricted extracts and review provenance; filenames or a `synthetic/` folder alone do not prove that content is synthetic. Public demonstrations must not reveal raw data or reconstructable restricted data. Share only documentation or outputs explicitly permitted by the current license and reviewed by a human.