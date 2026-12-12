"""Owner-authorized live evaluation for Braid Studio.

The suite uses synthetic fixtures only and never creates a database, loads GRID files, or runs during
normal tests. Paid API calls require both an explicit CLI flag and an owner authorization environment
variable. It is intentionally separate from the application server.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from typing import Any, Literal

from matchbraid.registries import default_registry
from matchbraid.studio.providers import StudioError
from matchbraid.studio.service import StudioService
from matchbraid.workspaces.spec import spec_digest

EVALUATION_SESSION_ID = "0" * 32
_LIVE_AUTH_VALUE = "owner-authorized"


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    intent: str
    expectation: Literal["candidate", "unsupported"]
    metric_id: str | None = None
    required_filters: tuple[str, ...] = ()
    revision_of: str | None = None
    expected_table_sort: str | None = None


EVALUATION_CASES: tuple[EvaluationCase, ...] = (
    EvaluationCase(
        case_id="usage-overview",
        intent=(
            "Show metadata-observed champion usage by team and champion for eligible completed games, "
            "with a distribution chart and a data table."
        ),
        expectation="candidate",
        metric_id="lol.metadata.observed-champion-usage.v1",
    ),
    EvaluationCase(
        case_id="pick-ban-counts",
        intent=(
            "Show observed pick and ban counts from the synthetic draft dataset, sorted by highest "
            "count, with a chart and table."
        ),
        expectation="candidate",
        metric_id="lol.draft.observed-counts.v1",
    ),
    EvaluationCase(
        case_id="filtered-usage",
        intent="Create a champion usage workspace with team and patch filters and a data table.",
        expectation="candidate",
        metric_id="lol.metadata.observed-champion-usage.v1",
        required_filters=("team", "patch"),
    ),
    EvaluationCase(
        case_id="unsupported-historical",
        intent="Show historical bans and draft order for real GRID matches.",
        expectation="unsupported",
    ),
    EvaluationCase(
        case_id="revision",
        intent="Revise this workspace to sort the usage table by ascending observed-game count.",
        expectation="candidate",
        metric_id="lol.metadata.observed-champion-usage.v1",
        revision_of="filtered-usage",
        expected_table_sort="count_asc",
    ),
)


def _usage_totals() -> dict[str, int]:
    return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def run_evaluation(service: StudioService) -> dict[str, Any]:
    """Run the five cases and return a safe summary without raw prompts or provider payloads."""
    cases: list[dict[str, Any]] = []
    candidates: dict[str, Any] = {}
    totals = _usage_totals()
    all_ok = True

    for case in EVALUATION_CASES:
        started = time.perf_counter()
        base_spec = candidates.get(case.revision_of) if case.revision_of else None
        error_code: str | None = None
        actual = "error"
        validation_status: str | None = None
        candidate_digest: str | None = None
        usage = _usage_totals()
        try:
            result = service.generate(
                intent=case.intent,
                game="lol",
                session_id=EVALUATION_SESSION_ID,
                base_spec=base_spec,
            )
            actual = result.status
            usage = {
                "prompt_tokens": result.usage.prompt_tokens or 0,
                "completion_tokens": result.usage.completion_tokens or 0,
                "total_tokens": result.usage.total_tokens or 0,
            }
            if case.expectation == "unsupported":
                case_ok = result.status == "unsupported"
            else:
                case_ok = result.status == "candidate" and result.candidate is not None
                if result.candidate is not None:
                    validation_status = result.validation.status if result.validation else None
                    case_ok = case_ok and validation_status == "ready"
                    case_ok = case_ok and result.candidate.workspace.game == "lol"
                    candidate_digest = spec_digest(result.candidate)
                    if case.metric_id is not None:
                        case_ok = case_ok and any(
                            component.metric_id == case.metric_id for component in result.candidate.components
                        )
                    if case.required_filters:
                        filter_kinds = {filter_.kind for filter_ in result.candidate.shared_filters}
                        case_ok = case_ok and set(case.required_filters) <= filter_kinds
                    if case.expected_table_sort is not None:
                        case_ok = case_ok and any(
                            component.component_id == "table.data"
                            and component.parameters.get("sort") == case.expected_table_sort
                            for component in result.candidate.components
                        )
                    if case.case_id in {"filtered-usage", "revision"}:
                        candidates[case.case_id] = result.candidate
        except StudioError as error:
            case_ok = False
            error_code = error.code
        elapsed_ms = round((time.perf_counter() - started) * 1000)
        for key in totals:
            totals[key] += usage[key]
        all_ok = all_ok and case_ok
        cases.append(
            {
                "case_id": case.case_id,
                "expected": case.expectation,
                "actual": actual,
                "ok": case_ok,
                "revision_of": case.revision_of,
                "validation_status": validation_status,
                "candidate_digest": candidate_digest,
                "error_code": error_code,
                "elapsed_ms": elapsed_ms,
                "usage": usage,
            }
        )

    estimated_cost: float | None = None
    if service.provider.model == "gpt-4o-mini":
        estimated_cost = round(
            totals["prompt_tokens"] * 0.15 / 1_000_000 + totals["completion_tokens"] * 0.60 / 1_000_000,
            6,
        )
    return {
        "provider": service.provider.name,
        "model": service.provider.model,
        "data_mode": service.data_mode,
        "cases": cases,
        "usage": totals,
        "estimated_cost_usd": estimated_cost,
        "ok": all_ok,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-paid-api",
        action="store_true",
        help="Confirm owner authorization for paid OpenAI API requests.",
    )
    args = parser.parse_args(argv)
    if not args.confirm_paid_api or os.environ.get("MATCHBRAID_LIVE_EVAL_AUTHORIZED") != _LIVE_AUTH_VALUE:
        sys.stderr.write(
            "Refusing paid evaluation. Set MATCHBRAID_LIVE_EVAL_AUTHORIZED=owner-authorized "
            "and pass --confirm-paid-api after explicit owner authorization.\n"
        )
        return 2
    env = {
        **os.environ,
        "MATCHBRAID_DATA_MODE": "synthetic",
        "MATCHBRAID_METADATA_EXPORT": "",
        "MATCHBRAID_METADATA_ATTESTATION": "",
        "MATCHBRAID_AI_PROVIDER": "openai",
    }
    from matchbraid.config import ConfigError, Settings

    try:
        settings = Settings.from_env(env)
        service = StudioService.from_settings(settings, default_registry())
        report = run_evaluation(service)
    except ConfigError as error:
        sys.stderr.write(f"matchbraid: configuration rejected: {error}\n")
        return 2
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
