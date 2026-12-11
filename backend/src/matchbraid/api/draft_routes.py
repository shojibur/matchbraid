"""Fearless Draft planning API: deterministic assessment and coach-authored scenarios."""

from __future__ import annotations

from fastapi import APIRouter, Request

from matchbraid.analytics.evidence import (
    EvidenceRecord,
    RuleEvidenceContext,
    RuleFinding,
    evidence_ref,
)
from matchbraid.analytics.lol_draft import SampleSummary, SourceReference
from matchbraid.api.envelopes import ERROR_RESPONSES, AppError, Envelope, ErrorCode, meta
from matchbraid.draft_rules.catalog import catalog_payload
from matchbraid.draft_rules.codec import (
    apply_command,
    assess_scenario,
    plan_to_scenario,
    scenario_digest,
)
from matchbraid.draft_rules.contracts import (
    CatalogResponse,
    DraftApplyRequest,
    DraftApplyResponse,
    DraftAssessmentModel,
    DraftAssessmentRequest,
    DraftBinding,
    GameAvailabilityModel,
    PoolAvailabilityModel,
    RuleIssueModel,
    RulesProfileModel,
)
from matchbraid.draft_rules.lol_fearless import (
    FST_2025_FEARLESS,
    RULES_RULEBOOK_URL,
    DraftPlanAssessment,
    DraftRuleError,
    RuleIssue,
)
from matchbraid.registries import Registry
from matchbraid.workspaces.spec import DraftScenario

router = APIRouter(prefix="/api/v1/draft-rules", tags=["draft-rules"], responses=ERROR_RESPONSES)


def _profile_model() -> RulesProfileModel:
    return RulesProfileModel(
        profile_id=FST_2025_FEARLESS.profile_id,
        name=FST_2025_FEARLESS.name,
        source_title=FST_2025_FEARLESS.source_title,
        source_url=FST_2025_FEARLESS.source_url,
        applicability=FST_2025_FEARLESS.applicability,
        standard_bans_per_team=FST_2025_FEARLESS.standard_bans_per_team,
        picks_per_team=FST_2025_FEARLESS.picks_per_team,
    )


def _issue_model(issue: RuleIssue) -> RuleIssueModel:
    return RuleIssueModel(
        code=issue.code,
        message=issue.message,
        game_id=issue.game_id,
        team_id=issue.team_id,
        champion_id=issue.champion_id,
        projected=issue.projected,
    )


def _assessment_model(
    assessment: DraftPlanAssessment,
    *,
    digest: str,
    evidence_ref: str,
) -> DraftAssessmentModel:
    return DraftAssessmentModel(
        valid=assessment.valid,
        issues=[_issue_model(issue) for issue in assessment.issues],
        games=[
            GameAvailabilityModel(
                game_id=game.game_id,
                game_number=game.game_number,
                confirmed_fearless_champion_ids=list(game.confirmed_fearless_champion_ids),
                projected_fearless_champion_ids=list(game.projected_fearless_champion_ids),
                unavailable_champion_ids=list(game.unavailable_champion_ids),
                available_champion_ids=list(game.available_champion_ids),
                pools=[
                    PoolAvailabilityModel(
                        team_id=pool.team_id,
                        role=pool.role.value,
                        champion_ids=list(pool.champion_ids),
                        remaining_champion_ids=list(pool.remaining_champion_ids),
                        depleted=pool.depleted,
                        source=pool.source,
                    )
                    for pool in game.pools
                ],
            )
            for game in assessment.games
        ],
        rules_profile=_profile_model(),
        scenario_digest=digest,
        evidence_ref=evidence_ref,
        evidence_classification="hypothetical_scenario",
    )


def _sample(scenario: DraftScenario, assessment: DraftPlanAssessment) -> SampleSummary:
    issue_games = {issue.game_id for issue in assessment.issues if issue.game_id is not None}
    eligible_games = sum(1 for game in scenario.games if game.game_id not in issue_games)
    picks = sum(1 for game in scenario.games for selection in game.selections if selection.action == "pick")
    bans = sum(1 for game in scenario.games for selection in game.selections if selection.action == "ban")
    return SampleSummary(
        in_scope_game_count=len(scenario.games),
        eligible_game_count=eligible_games,
        excluded_game_count=len(scenario.games) - eligible_games,
        coverage_numerator=eligible_games,
        coverage_denominator=len(scenario.games),
        counted_pick_actions=picks,
        counted_ban_actions=bans,
        duplicate_records_ignored=0,
        eligible_series_count=1,
        eligible_patches=[],
        first_played_on=None,
        last_played_on=None,
        exclusion_reasons=[],
    )


def _record_evidence(
    request: Request,
    *,
    scenario: DraftScenario,
    assessment: DraftPlanAssessment,
    digest: str,
    binding: DraftBinding | None,
) -> str:
    registry: Registry = request.app.state.registry
    workspace_id = binding.workspace_id if binding and binding.workspace_id else "0" * 32
    revision = binding.revision if binding and binding.revision else 1
    spec_digest = binding.spec_digest if binding and binding.spec_digest else digest
    instance_id = binding.instance_id if binding and binding.instance_id else "draft-board"
    record = EvidenceRecord(
        evidence_ref="",
        classification="hypothetical_scenario",
        data_mode="synthetic",
        synthetic=True,
        metric_id="lol.fearless.draft-validation",
        metric_name="Fearless Draft rule validation",
        metric_version=1,
        calculation_version=f"{FST_2025_FEARLESS.profile_id}/1.0.0",
        calculation_definition=(
            "Deterministic validation of coach-authored selections against the FST 2025 Fearless profile. "
            "Completed-game picks are confirmed locks; earlier hypothetical picks are projected locks."
        ),
        unit_of_analysis="One coach-authored best-of-series planning scenario.",
        eligibility_policy=[
            "A champion selected in a completed earlier game is unavailable to both teams in later games.",
            "Earlier hypothetical picks are shown as projected locks and may not be selected in later games.",
            "Each team may register at most five picks and five standard bans per game; "
            "a champion appears once per game.",
            "Completed games require five picks and five standard bans per team and are immutable until reopened.",
        ],
        dataset_id="coach-authored-scenario",
        dataset_version=scenario.champion_catalog_version,
        dataset_digest=digest,
        registry_version=registry.version,
        workspace_id=workspace_id,
        workspace_revision=revision,
        spec_digest=spec_digest,
        instance_id=instance_id,
        component_id="draft.selection-board",
        applied_filters=[],
        parameters={
            "best_of": scenario.best_of,
            "rules_profile_id": scenario.rules_profile_id,
            "champion_catalog_version": scenario.champion_catalog_version,
        },
        sample=_sample(scenario, assessment),
        source_references=[
            SourceReference(
                ref=FST_2025_FEARLESS.source_url,
                status="eligible",
                exclusion_reason=None,
            ),
            SourceReference(
                ref=RULES_RULEBOOK_URL,
                status="eligible",
                exclusion_reason=None,
            ),
            SourceReference(
                ref=f"synthetic://fearless-catalog/{scenario.champion_catalog_version}",
                status="eligible",
                exclusion_reason=None,
            ),
            SourceReference(
                ref="coach-authored://champion-pools",
                status="eligible",
                exclusion_reason=None,
            ),
        ],
        source_references_truncated=False,
        limitations=[
            "Coach-authored hypothetical scenario; no historical performance or GRID evidence is used.",
            "Projected Fearless locks are planning consequences, not completed-game facts.",
            "No proficiency, win probability, strategic effectiveness, or recommendations are calculated.",
        ],
        rule_context=RuleEvidenceContext(
            rules_profile_id=FST_2025_FEARLESS.profile_id,
            rules_profile_version=1,
            rules_source_title=FST_2025_FEARLESS.source_title,
            rules_source_url=FST_2025_FEARLESS.source_url,
            scenario_digest=digest,
            findings=[
                RuleFinding(
                    code=issue.code,
                    message=issue.message,
                    game_id=issue.game_id,
                    team_id=issue.team_id,
                    champion_id=issue.champion_id,
                    projected=issue.projected,
                )
                for issue in assessment.issues
            ],
        ),
    )
    reference = evidence_ref(record.model_dump(mode="json", exclude={"evidence_ref"}))
    record = record.model_copy(update={"evidence_ref": reference})
    request.app.state.evidence_store.put(record)
    return reference


@router.get("/profile")
def profile(request: Request) -> Envelope[RulesProfileModel]:
    return Envelope(data=_profile_model(), meta=meta(request))


@router.get("/catalog")
def catalog(request: Request) -> Envelope[CatalogResponse]:
    return Envelope(data=CatalogResponse.model_validate(catalog_payload()), meta=meta(request))


@router.post("/assess", response_model=Envelope[DraftAssessmentModel])
def assess(body: DraftAssessmentRequest, request: Request) -> Envelope[DraftAssessmentModel]:
    try:
        assessment = assess_scenario(body.scenario)
    except DraftRuleError as error:
        raise AppError(422, ErrorCode.REQUEST_INVALID, error.issues[0].message, field_path="body.scenario") from error
    digest = scenario_digest(body.scenario)
    reference = _record_evidence(
        request, scenario=body.scenario, assessment=assessment, digest=digest, binding=body.binding
    )
    return Envelope(
        data=_assessment_model(assessment, digest=digest, evidence_ref=reference),
        meta=meta(request),
    )


@router.post("/apply", response_model=Envelope[DraftApplyResponse])
def apply(body: DraftApplyRequest, request: Request) -> Envelope[DraftApplyResponse]:
    try:
        current_assessment = assess_scenario(body.scenario)
    except DraftRuleError as error:
        raise AppError(422, ErrorCode.REQUEST_INVALID, error.issues[0].message, field_path="body.scenario") from error
    command_issues: list[RuleIssue] = []
    try:
        plan = apply_command(body.scenario, body.command)
        updated = plan_to_scenario(plan, body.scenario)
        assessment = assess_scenario(updated)
    except DraftRuleError as error:
        command_issues = list(error.issues)
        updated = body.scenario
        assessment = current_assessment
    digest = scenario_digest(updated)
    reference = _record_evidence(request, scenario=updated, assessment=assessment, digest=digest, binding=body.binding)
    return Envelope(
        data=DraftApplyResponse(
            scenario=updated,
            assessment=_assessment_model(assessment, digest=digest, evidence_ref=reference),
            command_issues=[_issue_model(issue) for issue in command_issues],
            evidence_ref=reference,
            evidence_classification="hypothetical_scenario",
        ),
        meta=meta(request),
    )
