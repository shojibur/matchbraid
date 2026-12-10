# Data Governance

- Before any GRID work, read the official GRID repository's README, AGENTS.md, and current LICENSE.md; the data is proprietary and optional for the hackathon.
- Keep the GRID repository outside MatchBraid and use `STL_DATA_DIR` (default `../stl-hackathon-2026-grid-starter`) only after data access is explicitly approved.
- Never commit, redistribute, upload, publish, or commercially use GRID data; do not commit restricted data to a private repository either.
- Use public documentation, original schemas, and synthetic fixtures for AI-assisted development. Process any approved real data locally with deterministic application code; do not send raw GRID data to external AI providers under MatchBraid policy.
- Use metadata indexes before event feeds. Stream compressed feeds; account for partial event states, invalid sessions, restarted games, and reversed events; use validated records and preserve source references.
- Keep raw, derived, cached, or reconstructable datasets and local analytical databases in external or ignored locations; never expose raw data through public APIs or downloads.
- Do not fabricate missing data or results. Preserve provenance and analytical reproducibility.
- GRID use is limited by the official license to the authorized hackathon purpose and period. Confirm current license terms and permissions before future use, including any use after the event.