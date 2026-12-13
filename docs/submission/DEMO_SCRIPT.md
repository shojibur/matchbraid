# MatchBraid — three-minute demonstration script

**Setup:** Run the fictional demo and open the Command Center. All data is synthetic. Runtime AI is disabled. Use a 1600×1100 browser window and the pre-opened tabs below if possible.

## 0:00–0:25 — Product overview

**Say:** “MatchBraid connects scouting, draft planning, decision practice, and a printable coach brief. Everything you see is explicitly synthetic; the AI switch is off.”

- Show the Command Center and **Start here** card.
- Point out the two games and the source-coverage card.
- Open a saved analytical workspace.

## 0:25–1:00 — Analytical workspace and Evidence DNA

**Say:** “A workspace is a typed configuration, not a generated script. The server validates the metric, filters, and revision before it runs.”

- Change a team/patch filter and show the table/chart update.
- Open **Evidence DNA** for one result.
- Point out dataset identity, filters, sample counts, source references, and limitations.
- Save a finding if the preparation session is available.

## 1:00–1:35 — VALORANT spatial and visual builder

**Say:** “The same platform supports VALORANT without a second renderer. These are recorded cast locations, not landing or effect positions.”

- Switch to **VALORANT** and open the demo utility workspace.
- Toggle density, zoom/reset, and select one region.
- Select a marker and open its event inspection.
- Open the **Visual builder** for a saved workspace; show component, metric, layout, and filter controls.

## 1:35–2:10 — Fearless and Decision Drill

**Say:** “Coaches can compare hypothetical branches, then rehearse a decision. The drill does not grade the choice or reveal future events early.”

- Open the Fearless strategy workspace and show the two saved scenario branches.
- Open **Decision Drills**, select the demo drill, and show the pre-reveal events.
- Choose a response and record it.
- Click **Reveal subsequent events** and show the recorded-synthetic label and coach feedback.

## 2:10–2:40 — Strategy Playbook and Coach Brief

**Say:** “The playbook keeps coach-authored strategy, evidence snapshots, and drill links together. Preparation and the brief carry those references forward.”

- Open the demo strategy in **Strategy Playbook**.
- Show its linked drill, workspace, and tags.
- Open the match preparation session and show attached workspaces, findings, drill, and strategy.
- Open the read-only **Coach Brief** and finish on the tactical plan/checklist.

## 2:40–3:00 — Boundaries and close

**Say:** “The release is honest about scope: synthetic fixtures only, no real GRID activation, no paid AI request, and no win-probability or causal-synergy claims. Owner-local tooling for real metadata is gated behind genuine review and source-bound attestation.”

- Show the runtime status: demonstration data, real match feed not connected, AI disabled.
- End on the Coach Brief or the Command Center **Start here** card.

## Fallback

If a browser query fails, refresh once, then use the pre-opened saved workspaces. The Docker stack health endpoint is `/api/v1/ready`; the demo command is `cd backend && uv run --frozen python -m matchbraid.demo`.
