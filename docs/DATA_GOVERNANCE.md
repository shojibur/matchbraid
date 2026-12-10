# Data Governance

## Source and authorization

The official [GRID starter repository](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter) contains proprietary data and is not open source or open data. The complete [GRID Data License](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md) was retrieved and reviewed on 2026-12-10. It is separate from any license that may later be approved for original MatchBraid application code; a MatchBraid code license would not grant rights to GRID data or other third-party intellectual property. No MatchBraid code license has been selected or added.

The current GRID license is proprietary and all rights reserved. In summary:

- **Limited project license (§2):** During the Hackathon Period only, a Participant receives limited, personal, revocable, non-exclusive, non-transferable, and non-sublicensable permission to use the Data solely to build, test, demonstrate, submit, and have a hackathon Project judged, subject to the license.
- **Prohibited uses (§3):** Except for §4's express permissions, the license prohibits redistribution, commercial use, use outside the Project or after the Hackathon Period, training/fine-tuning/evaluating a machine-learning model made available outside the Project or used after the Hackathon Period, harmful identification/profiling, removing notices, and sublicensing or transferring rights.
- **Narrow sharing and AI permissions (§4):** Data may be shared with other Participants on the same team. A Project, including results, statistics, charts, and other derived outputs, may be shown to hackathon judges and organizers and at hackathon demos and events. A submission may contain only small Data excerpts reasonably necessary to demonstrate the Project; otherwise, the Project should load Data from the GRID repository rather than bundle it. AI tools may process Data for the Project only when their terms do not give providers rights to publish, redistribute, or train on it; any offered option to exclude inputs from training or retention must be enabled.
- **End of use (§6):** The license ends automatically at the end of the Hackathon Period, or earlier on breach, disqualification, or withdrawal, and the Licensor may revoke it at any time. When it ends, use of the Data and derivatives containing it must stop unless written permission says otherwise. Copies need not be deleted unless the Licensor gives written notice; that does not permit continued use. Sections 3, 5–9 survive expiration.
- **Project ownership and third-party rights (§§5, 7):** Participants retain rights in original Project code and materials, subject to the Official Rules; the GRID license grants no rights to the Data beyond §2, and Project portions containing Data remain subject to its terms. GRID event files are owned by GRID eSports GmbH and Riot Games, Inc.; other Data is owned by Cloud9. No rights to Cloud9, JetBrains, GRID, Riot, team, league, or player names, logos, or trademarks are granted. League of Legends and VALORANT are Riot Games trademarks, and the Data is not endorsed by Riot Games.

These are summaries, not substitutes for the current license. Before any future data access, obtain explicit task approval and reread the current GRID README, `AGENTS.md`, and complete `LICENSE.md`; check the authorized purpose and period. The source also requires following the Official Rules, and written permission from Cloud9 through official organizer channels for uses not permitted by the license.

**MatchBraid's stricter policy:** Even though §4(c) permits some AI-tool use under its conditions, MatchBraid policy prohibits sending raw GRID data to external AI providers. Restricted derived datasets must also remain out of external services and AI context. Use public documentation, original schemas, and synthetic fixtures for AI-assisted work; process any separately approved real data locally with deterministic application code. This project policy does not relax the GRID license or its provider restrictions.

**Access status:** No GRID data has been downloaded, cloned, or processed for this foundation. The full license text has been reviewed; this does not approve data access or establish permission for any particular future use.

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
- No provider setting authorizes sending raw GRID data to an external AI provider under MatchBraid policy. Any proposed change to this policy requires explicit owner approval and review of provider terms and the current GRID license, and cannot grant rights beyond the license.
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

Use clearly synthetic fixtures for public automated tests. Keep them distinct from restricted extracts and review provenance; filenames or a `synthetic/` folder alone do not prove that content is synthetic. The §4(b) judge/demo permission covers showing the Project and its results, statistics, charts, and other derived outputs; it is not general permission to publish the Data. Only small excerpts reasonably necessary to demonstrate the Project may appear in a submission. MatchBraid's internal policy remains stricter: public materials and demos must not expose raw or reconstructable restricted data, and any judge-facing output or proposed excerpt must be human-reviewed and limited to what is necessary. Do not infer permission to disclose raw data at a demo from the permission to show derived Project outputs.