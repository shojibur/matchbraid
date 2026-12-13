"""Explicit fictional demonstration initializer for local product review.

Run only when requested:
    cd backend && uv run --frozen python -m matchbraid.demo

It creates a labeled synthetic preparation journey and never overwrites existing demo or user
artifacts. It does not enable AI, GRID, or real metadata mode.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient

from matchbraid.config import Settings
from matchbraid.draft_rules.catalog import CATALOG_VERSION, CHAMPION_IDS
from matchbraid.draft_rules.codec import plan_to_scenario
from matchbraid.draft_rules.lol_fearless import (
    ActionKind,
    ChampionPool,
    Role,
    add_selection,
    create_plan,
)
from matchbraid.main import create_app
from matchbraid.studio.service import StudioService
from matchbraid.studio.testing import DeterministicStudioProvider
from matchbraid.workspaces.spec import DraftScenario, Origin, ScenarioGame

DEMO_PREFIX = "DEMO M8A — "
DEMO_TEMPLATE_ID = "demo-m8a"
SESSION_TITLE = f"{DEMO_PREFIX}Upcoming Match Preparation"
USAGE_TITLE = f"{DEMO_PREFIX}Opponent Champion Usage"
DRAFT_TITLE = f"{DEMO_PREFIX}Fearless Strategy"
STUDIO_TITLE = f"{DEMO_PREFIX}Simulation Studio Workspace"
VALORANT_SESSION_TITLE = f"{DEMO_PREFIX}VALORANT Match Preparation"
VALORANT_MAP_TITLE = f"{DEMO_PREFIX}VALORANT Map Review"
VALORANT_UTILITY_TITLE = f"{DEMO_PREFIX}VALORANT Utility Review"


@dataclass(frozen=True)
class DemoResult:
    session_id: str
    workspace_ids: dict[str, str]
    created: bool


def _success(response: Any, status: int = 200) -> Any:
    if response.status_code != status:
        raise RuntimeError(f"Demo request failed ({response.status_code}): {response.text[:500]}")
    return response.json()["data"]


def _tool_spec(client: TestClient, tool_id: str) -> dict[str, Any]:
    tools = _success(client.get("/api/v1/predefined-tools"))
    return next(tool["spec"] for tool in tools if tool["tool_id"] == tool_id)


def _create_workspace(client: TestClient, spec: dict[str, Any], title: str) -> Any:
    spec = json.loads(json.dumps(spec))
    spec["workspace"]["title"] = title
    spec["workspace"]["origin"] = {"kind": "predefined_tool", "template_id": None}
    return _success(client.post("/api/v1/workspaces", json=spec), 201)


def _create_simulation_workspace(client: TestClient) -> Any:
    service: StudioService = client.app.state.studio_service  # type: ignore[attr-defined]
    result = service.generate(
        intent="Create a champion usage workspace with chart, table and filters",
        game="lol",
        session_id="d" * 32,
        base_spec=None,
    )
    if result.status != "candidate" or result.candidate is None:
        raise RuntimeError("Simulation provider did not produce a candidate")
    candidate = result.candidate.model_copy(
        update={
            "workspace": result.candidate.workspace.model_copy(
                update={
                    "title": STUDIO_TITLE,
                    "description": "SIMULATION PROVIDER — fictional demonstration workspace.",
                    "origin": Origin(kind="ai_generated", template_id=None),
                }
            )
        }
    )
    return _success(
        client.post("/api/v1/workspaces", json=candidate.model_dump(mode="json")),
        201,
    )


def _draft_scenarios() -> tuple[dict[str, Any], dict[str, Any]]:
    team_ids = ("synthetic-sentinels", "synthetic-titans")
    pools = (
        ChampionPool(team_ids[0], Role.TOP, ("synthetic-fearless-01",)),
        ChampionPool(team_ids[1], Role.JUNGLE, ("synthetic-fearless-03", "synthetic-fearless-04")),
    )
    baseline_plan = create_plan(
        session_id="baseline",
        best_of=5,
        team_ids=team_ids,
        champion_ids=CHAMPION_IDS,
        pools=pools,
    )
    baseline_plan = add_selection(
        baseline_plan,
        game_id="game-1",
        team_id=team_ids[0],
        action=ActionKind.PICK,
        champion_id="synthetic-fearless-01",
        role=Role.TOP,
    )
    alternative_plan = create_plan(
        session_id="alternative",
        best_of=5,
        team_ids=team_ids,
        champion_ids=CHAMPION_IDS,
        pools=pools,
    )
    alternative_plan = add_selection(
        alternative_plan,
        game_id="game-1",
        team_id=team_ids[0],
        action=ActionKind.PICK,
        champion_id="synthetic-fearless-02",
        role=Role.TOP,
    )
    template = DraftScenario(
        scenario_id="baseline",
        name="Baseline",
        rules_profile_id="lol-fst-2025-fearless-v1",
        champion_catalog_version=CATALOG_VERSION,
        best_of=5,
        team_ids=list(team_ids),
        games=[
            ScenarioGame(
                game_id="game-1",
                game_number=1,
                status="hypothetical",
                blue_team_id=team_ids[0],
                red_team_id=team_ids[1],
                selections=[],
            )
        ],
        pools=[],
    )
    baseline = plan_to_scenario(baseline_plan, template)
    alternative = plan_to_scenario(
        alternative_plan,
        template.model_copy(update={"scenario_id": "alternative", "name": "Aggressive alternative"}),
    )
    return baseline.model_dump(mode="json"), alternative.model_dump(mode="json")


def _create_valorant_demo(client: TestClient) -> dict[str, str]:
    existing_sessions = _success(client.get("/api/v1/match-preparations", params={"game": "valorant"}))["items"]
    existing = next(
        (item for item in existing_sessions if item["title"] == VALORANT_SESSION_TITLE),
        None,
    )
    if existing is not None:
        return {}
    workspaces = _success(client.get("/api/v1/workspaces", params={"game": "valorant"}))["items"]
    if any(item["title"].startswith(DEMO_PREFIX) for item in workspaces):
        raise RuntimeError(
            "Demo VALORANT workspaces already exist without the demo preparation session; "
            "refusing to overwrite or duplicate them."
        )
    map_workspace = _create_workspace(
        client,
        _tool_spec(client, "valorant-map-performance-review"),
        VALORANT_MAP_TITLE,
    )
    utility_workspace = _create_workspace(
        client,
        _tool_spec(client, "valorant-utility-explorer"),
        VALORANT_UTILITY_TITLE,
    )
    session = _success(
        client.post(
            "/api/v1/match-preparations",
            json={
                "game": "valorant",
                "our_team": "Synthetic Vanguard",
                "opponent": "Synthetic Northstar",
                "planned_match_date": "2026-12-21",
                "best_of": 3,
                "title": VALORANT_SESSION_TITLE,
                "coach_notes": "Fictional VALORANT demonstration only; no real teams or match data.",
                "historical_period": "Synthetic demo context only",
                "tournament_context": "Fictional demonstration — not a real tournament",
                "objectives": [
                    "Review map and side performance",
                    "Inspect synthetic ability-cast locations",
                ],
            },
        ),
        201,
    )
    revision = session["revision"]
    for workspace, role in ((map_workspace, "scouting"), (utility_workspace, "scouting")):
        session = _success(
            client.put(
                f"/api/v1/match-preparations/{session['session_id']}/workspaces/{workspace['id']}",
                json={
                    "expected_revision": revision,
                    "workspace_id": workspace["id"],
                    "role": role,
                    "scenario_id": None,
                },
            )
        )
        revision = session["revision"]
    map_query = _success(
        client.post(
            "/api/v1/queries",
            json={
                "workspace_id": map_workspace["id"],
                "revision": map_workspace["revision"],
                "spec_digest": map_workspace["content_digest"],
                "instance_id": "map-table",
                "filters": {},
            },
        )
    )
    session = _success(
        client.post(
            f"/api/v1/match-preparations/{session['session_id']}/findings",
            json={
                "expected_revision": revision,
                "evidence_ref": map_query["evidence_ref"],
                "workspace_id": map_workspace["id"],
                "instance_id": "map-table",
                "note": "Synthetic map and starting-side performance; no real match history.",
            },
        )
    )
    revision = session["revision"]
    spatial_query = _success(
        client.post(
            "/api/v1/queries",
            json={
                "workspace_id": utility_workspace["id"],
                "revision": utility_workspace["revision"],
                "spec_digest": utility_workspace["content_digest"],
                "instance_id": "utility-map",
                "filters": {},
            },
        )
    )
    session = _success(
        client.post(
            f"/api/v1/match-preparations/{session['session_id']}/findings",
            json={
                "expected_revision": revision,
                "evidence_ref": spatial_query["evidence_ref"],
                "workspace_id": utility_workspace["id"],
                "instance_id": "utility-map",
                "note": "Synthetic cast-location snapshot; not a landing or effect location.",
            },
        )
    )
    revision = session["revision"]

    drill_sources = _success(client.get("/api/v1/drills/sources", params={"game": "valorant"}))
    drill_source = next(
        (source for source in drill_sources if source["source_type"] == "round" and source["event_count"] >= 2),
        drill_sources[0],
    )
    drill = _success(
        client.post(
            "/api/v1/drills",
            json={
                "game": "valorant",
                "title": f"{DEMO_PREFIX}VALORANT Round Decision Review",
                "source_type": drill_source["source_type"],
                "source_id": drill_source["source_id"],
                "decision_index": min(2, drill_source["event_count"]),
                "visible_context": "Fictional synthetic round; inspect the decision before later events.",
                "decision_point": "Choose a response before the recorded synthetic sequence continues.",
                "question": "Which fictional tactical response should staff discuss?",
                "responses": [
                    {
                        "response_id": "demo-val-response-a",
                        "label": "Option A",
                        "text": "Hold the current synthetic setup.",
                    },
                    {
                        "response_id": "demo-val-response-b",
                        "label": "Option B",
                        "text": "Rotate to the alternate synthetic setup.",
                    },
                ],
                "coach_feedback": "Demo feedback: compare the coach-authored options without grading.",
                "discussion_notes": "Synthetic event order only; no real match outcome is claimed.",
            },
        ),
        201,
    )
    _success(client.put(f"/api/v1/drills/{drill['drill_id']}/preparations/{session['session_id']}"))

    maps = _success(client.get("/api/v1/playbook/maps", params={"game": "valorant"}))
    map_geometry = maps[0]
    strategy = _success(
        client.post(
            "/api/v1/playbook",
            json={
                "game": "valorant",
                "title": f"{DEMO_PREFIX}VALORANT Utility Review Strategy",
                "category": "Utility review",
                "description": "Reusable fictional strategy for reviewing synthetic spatial evidence.",
                "tags": ["demo", "valorant", "utility", "synthetic"],
                "objectives": ["Review cast-location density", "Compare map and side context"],
                "execution_notes": "Use the spatial workspace and linked drill before revealing later events.",
                "alternatives": [
                    {
                        "alternative_id": "demo-val-alternative-1",
                        "strategy_id": None,
                        "title": "Alternative setup",
                        "description": "A coach-authored hypothetical branch; no effectiveness claim.",
                    }
                ],
                "map_annotations": [
                    {
                        "annotation_id": "demo-val-annotation-1",
                        "map_id": map_geometry["map_id"],
                        "map_name": map_geometry["map_name"],
                        "x": round(map_geometry["width"] / 2, 1),
                        "y": round(map_geometry["height"] / 2, 1),
                        "label": "Demo review point",
                        "note": "Coach-authored marker on synthetic geometry; not an observed event.",
                        "geometry_version": map_geometry["geometry_version"],
                        "source": "coach_authored",
                    }
                ],
            },
        ),
        201,
    )
    _success(
        client.put(
            f"/api/v1/playbook/{strategy['strategy_id']}/workspaces/{utility_workspace['id']}",
            json={"workspace_id": utility_workspace["id"], "scenario_id": None},
        )
    )
    _success(
        client.put(
            f"/api/v1/playbook/{strategy['strategy_id']}/drills/{drill['drill_id']}",
            json={"drill_id": drill["drill_id"]},
        )
    )
    _success(client.put(f"/api/v1/playbook/{strategy['strategy_id']}/preparations/{session['session_id']}"))
    brief = session["brief"]
    brief.update(
        {
            "title": "Demo VALORANT Coach Brief",
            "summary": "Fictional VALORANT preparation summary using synthetic map, round, and spatial fixtures.",
            "opponent_tendencies": "Synthetic map and side context only — not real scouting.",
            "risks": "Do not treat demo output as evidence about a real opponent.",
            "tactical_plans": "Review cast-location density and side context before choosing a plan.",
            "training_priorities": "Run the linked synthetic decision drill before reveal.",
            "strategy_notes": "Use the linked Demo VALORANT Utility Review Strategy during staff review.",
            "drill_notes": "Record a response before revealing the synthetic round sequence.",
            "observations": [],
            "discussion_points": ["Which synthetic utility setup should staff review first?"],
            "checklist": [
                {
                    "item_id": "demo-val-check-1",
                    "label": "Review synthetic map performance",
                    "done": True,
                }
            ],
            "outstanding_questions": [],
        }
    )
    session = _success(
        client.put(
            f"/api/v1/match-preparations/{session['session_id']}/brief",
            json={"expected_revision": revision, "brief": brief},
        )
    )
    session = _success(
        client.patch(
            f"/api/v1/match-preparations/{session['session_id']}",
            json={"expected_revision": session["revision"], "status": "ready"},
        )
    )
    return {
        "valorant_session": session["session_id"],
        "valorant_map": map_workspace["id"],
        "valorant_utility": utility_workspace["id"],
        "valorant_drill": drill["drill_id"],
        "valorant_strategy": strategy["strategy_id"],
    }


def initialize_demo(settings: Settings) -> DemoResult:
    # The demo is explicitly synthetic; it never activates or mixes with owner-attested metadata.
    active_settings = settings.model_copy(
        update={"data_mode": "synthetic", "metadata_export": None, "metadata_attestation": None}
    )
    app = create_app(active_settings)
    app.state.studio_service = StudioService(
        registry=app.state.registry,
        provider=DeterministicStudioProvider(),
    )
    with TestClient(app, base_url="http://127.0.0.1") as client:
        existing_sessions = _success(client.get("/api/v1/match-preparations", params={"game": "lol"}))["items"]
        existing = next(
            (item for item in existing_sessions if item["title"] == SESSION_TITLE),
            None,
        )
        if existing is not None:
            return DemoResult(
                session_id=existing["session_id"],
                workspace_ids={},
                created=False,
            )

        workspaces = _success(client.get("/api/v1/workspaces", params={"game": "lol"}))["items"]
        demo_workspaces = [item for item in workspaces if item["title"].startswith(DEMO_PREFIX)]
        if demo_workspaces:
            raise RuntimeError(
                "Demo workspaces already exist without the demo preparation session; "
                "refusing to overwrite or duplicate them."
            )

        usage = _create_workspace(
            client,
            _tool_spec(client, "lol-metadata-usage-explorer"),
            USAGE_TITLE,
        )
        studio = _create_simulation_workspace(client)
        draft_spec = _tool_spec(client, "fearless-draft-lab")
        baseline, alternative = _draft_scenarios()
        draft_spec["scenarios"] = [baseline, alternative]
        for component in draft_spec["components"]:
            if component["component_id"] == "draft.selection-board":
                component["parameters"]["best_of"] = 5
        draft = _success(
            client.post(
                "/api/v1/workspaces",
                json={
                    **draft_spec,
                    "workspace": {
                        **draft_spec["workspace"],
                        "title": DRAFT_TITLE,
                        "origin": {"kind": "predefined_tool", "template_id": None},
                    },
                },
            ),
            201,
        )
        # Persist both scenario branches through the normal workspace revision path.
        draft = _success(
            client.put(
                f"/api/v1/workspaces/{draft['id']}",
                params={"expected_revision": draft["revision"]},
                json=draft["spec"],
            )
        )

        session = _success(
            client.post(
                "/api/v1/match-preparations",
                json={
                    "game": "lol",
                    "our_team": "Synthetic Sentinels",
                    "opponent": "Synthetic Titans",
                    "planned_match_date": "2026-12-20",
                    "best_of": 5,
                    "title": SESSION_TITLE,
                    "coach_notes": ("Fictional demonstration only. No real teams, players, or match data."),
                    "historical_period": "Synthetic demo context only — unavailable real history",
                    "tournament_context": "Fictional demonstration — not a real tournament",
                    "objectives": [
                        "Review opponent champion usage",
                        "Compare two Fearless openings",
                    ],
                },
            ),
            201,
        )
        revision = session["revision"]
        for workspace, role, scenario_id in (
            (usage, "scouting", None),
            (draft, "draft", "baseline"),
            (draft, "draft", "alternative"),
            (studio, "generated", None),
        ):
            session = _success(
                client.put(
                    f"/api/v1/match-preparations/{session['session_id']}/workspaces/{workspace['id']}",
                    json={
                        "expected_revision": revision,
                        "workspace_id": workspace["id"],
                        "role": role,
                        "scenario_id": scenario_id,
                    },
                )
            )
            revision = session["revision"]

        query = _success(
            client.post(
                "/api/v1/queries",
                json={
                    "workspace_id": usage["id"],
                    "revision": usage["revision"],
                    "spec_digest": usage["content_digest"],
                    "instance_id": "usage-chart",
                    "filters": {},
                },
            )
        )
        session = _success(
            client.post(
                f"/api/v1/match-preparations/{session['session_id']}/findings",
                json={
                    "expected_revision": revision,
                    "evidence_ref": query["evidence_ref"],
                    "workspace_id": usage["id"],
                    "instance_id": "usage-chart",
                    "note": "Observed champion usage from the fictional synthetic dataset.",
                },
            )
        )
        revision = session["revision"]

        comparison = _success(
            client.post(
                "/api/v1/draft-rules/compare",
                json={
                    "left": baseline,
                    "right": alternative,
                    "binding": {
                        "workspace_id": draft["id"],
                        "revision": draft["revision"],
                        "spec_digest": draft["content_digest"],
                        "instance_id": "draft-board",
                    },
                },
            )
        )
        if not comparison["workspace_binding_verified"]:
            raise RuntimeError("Demo comparison was not workspace-bound")
        session = _success(
            client.post(
                f"/api/v1/match-preparations/{session['session_id']}/findings",
                json={
                    "expected_revision": revision,
                    "evidence_ref": comparison["evidence_ref"],
                    "workspace_id": draft["id"],
                    "instance_id": "draft-board",
                    "note": "Two fictional Fearless openings; compare confirmed locks.",
                },
            )
        )
        revision = session["revision"]

        drill_sources = _success(client.get("/api/v1/drills/sources", params={"game": "lol"}))
        drill_source = next(source for source in drill_sources if source["source_type"] == "match")
        drill = _success(
            client.post(
                "/api/v1/drills",
                json={
                    "game": "lol",
                    "title": f"{DEMO_PREFIX}Fearless Decision Review",
                    "source_type": "match",
                    "source_id": drill_source["source_id"],
                    "decision_index": min(4, drill_source["event_count"]),
                    "visible_context": "Fictional synthetic draft; review the decision before revealing later picks.",
                    "decision_point": "Choose the next pick before the subsequent synthetic sequence is shown.",
                    "question": "Which fictional option should the coach discuss first?",
                    "responses": [
                        {
                            "response_id": "demo-response-a",
                            "label": "Option A",
                            "text": "Continue the current synthetic plan.",
                        },
                        {
                            "response_id": "demo-response-b",
                            "label": "Option B",
                            "text": "Switch to the alternative synthetic plan.",
                        },
                    ],
                    "coach_feedback": "Demo feedback: compare the coach-authored alternatives without grading.",
                    "discussion_notes": (
                        "Recorded synthetic events follow the response; no real match outcome is claimed."
                    ),
                },
            ),
            201,
        )
        _success(client.put(f"/api/v1/drills/{drill['drill_id']}/preparations/{session['session_id']}"))

        strategy = _success(
            client.post(
                "/api/v1/playbook",
                json={
                    "game": "lol",
                    "title": f"{DEMO_PREFIX}Fearless Review Strategy",
                    "category": "Fearless review",
                    "description": "Reusable fictional strategy for reviewing coach-authored branches.",
                    "tags": ["demo", "fearless", "synthetic"],
                    "objectives": ["Compare branches before match day", "Rehearse the chosen plan"],
                    "execution_notes": "Use the linked drill to discuss the decision before revealing later events.",
                    "alternatives": [
                        {
                            "alternative_id": "demo-alternative-1",
                            "strategy_id": None,
                            "title": "Alternative opening",
                            "description": "A coach-authored hypothetical branch; no effectiveness claim.",
                        }
                    ],
                    "map_annotations": [],
                },
            ),
            201,
        )
        _success(
            client.put(
                f"/api/v1/playbook/{strategy['strategy_id']}/workspaces/{draft['id']}",
                json={"workspace_id": draft["id"], "scenario_id": None},
            )
        )
        _success(
            client.put(
                f"/api/v1/playbook/{strategy['strategy_id']}/drills/{drill['drill_id']}",
                json={"drill_id": drill["drill_id"]},
            )
        )
        _success(client.put(f"/api/v1/playbook/{strategy['strategy_id']}/preparations/{session['session_id']}"))

        brief = session["brief"]
        brief.update(
            {
                "title": "Demo Coach Brief",
                "summary": (
                    "Fictional preparation summary. Observations come from synthetic fixtures; "
                    "strategy branches are hypothetical coach plans."
                ),
                "opponent_tendencies": "Synthetic usage context only — not real scouting.",
                "risks": "Do not treat demo output as evidence about a real opponent.",
                "tactical_plans": "Compare the two hypothetical Fearless openings before choosing.",
                "training_priorities": "Rehearse the selected branch and review checklist items.",
                "strategy_notes": "Use the linked Demo Fearless Review Strategy during staff review.",
                "drill_notes": "Run the linked Demo Fearless Decision Review before revealing subsequent events.",
                "observations": [
                    {
                        "observation_id": "demo-observation-1",
                        "text": "Coach-authored demonstration note; no real-world source.",
                        "created_at": "2026-12-12T00:00:00Z",
                    }
                ],
                "discussion_points": ["Which hypothetical branch should staff review first?"],
                "checklist": [
                    {
                        "item_id": "demo-check-1",
                        "label": "Review synthetic usage finding",
                        "done": True,
                    },
                    {
                        "item_id": "demo-check-2",
                        "label": "Confirm branch before match day",
                        "done": False,
                    },
                ],
                "outstanding_questions": [
                    {
                        "question_id": "demo-question-1",
                        "text": "Which synthetic branch should be rehearsed?",
                        "resolved": False,
                    }
                ],
            }
        )
        session = _success(
            client.put(
                f"/api/v1/match-preparations/{session['session_id']}/brief",
                json={"expected_revision": revision, "brief": brief},
            )
        )
        session = _success(
            client.patch(
                f"/api/v1/match-preparations/{session['session_id']}",
                json={"expected_revision": session["revision"], "status": "ready"},
            )
        )
        valorant_ids = _create_valorant_demo(client)
        return DemoResult(
            session_id=session["session_id"],
            workspace_ids={
                "usage": usage["id"],
                "draft": draft["id"],
                "studio": studio["id"],
                **valorant_ids,
            },
            created=True,
        )


def main() -> None:
    env = {
        **os.environ,
        "MATCHBRAID_DATA_MODE": "synthetic",
        "MATCHBRAID_METADATA_EXPORT": "",
        "MATCHBRAID_METADATA_ATTESTATION": "",
    }
    settings = Settings.from_env(env)
    try:
        result = initialize_demo(settings)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
    print(
        json.dumps(
            {
                "status": "created" if result.created else "already_initialized",
                "session_id": result.session_id,
                "workspace_ids": result.workspace_ids,
                "simulation_provider": True,
                "fictional": True,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
