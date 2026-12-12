"""Fearless Draft planning API: deterministic assessment and coach-authored scenarios."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass

from fastapi import APIRouter, Request

from matchbraid.analytics.evidence import (
    EvidenceRecord,
    RuleEvidenceContext,
    RuleFinding,
    ScenarioComparisonContext,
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
from matchbraid.draft_rules.comparison import compare_scenarios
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
    ScenarioComparisonModel,
    ScenarioComparisonRequest,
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
from matchbraid.workspaces.store import WorkspaceNotFoundError

router = APIRouter(prefix="/api/v1/draft-rules", tags=["draft-rules"], responses=ERROR_RESPONSES)


@dataclass(frozen=True)
class VerifiedBinding:
    workspace_id: str
    revision: int
    spec_digest: str
    instance_id: str
    scenario_persisted: bool
    source_scenario_digest: str


def _verify_binding(
    request: Request,
    scenario: DraftScenario,
    binding: DraftBinding | None,
) -> VerifiedBinding | None:
    if binding is None or binding.workspace_id is None:
        return None
    if binding.revision is None or binding.spec_digest is None or binding.instance_id is None:
        raise AppError(
            422,
            ErrorCode.REQUEST_INVALID,
            "A workspace binding requires workspace, revision, digest, and instance.",
            field_path="binding",
        )
    store = request.app.state.store
    try:
        stored = store.get(binding.workspace_id)
    except WorkspaceNotFoundError as error:
        raise AppError(
            404,
            ErrorCode.WORKSPACE_NOT_FOUND,
            "The bound workspace does not exist.",
            field_path="binding.workspace_id",
        ) from error
    if stored.revision != binding.revision or stored.content_digest != binding.spec_digest:
        raise AppError(
            409,
            ErrorCode.WORKSPACE_STALE,
            "The bound workspace revision or digest is stale.",
            field_path="binding.revision",
        )
    instance = next(
        (item for item in stored.spec.components if item.instance_id == binding.instance_id),
        None,
    )
    if instance is None or instance.component_id != "draft.selection-board":
        raise AppError(
            422,
            ErrorCode.REQUEST_INVALID,
            "The bound instance is not a draft selection board in this workspace.",
            field_path="binding.instance_id",
        )
    saved_scenario = next(
        (item for item in stored.spec.scenarios if item.scenario_id == scenario.scenario_id),
        None,
    )
    if saved_scenario is None:
        raise AppError(
            422,
            ErrorCode.REQUEST_INVALID,
            "The scenario is not part of the bound workspace.",
            field_path="binding.scenario_digest",
        )
    saved_digest = scenario_digest(saved_scenario)
    submitted_digest = scenario_digest(scenario)
    if binding.scenario_digest is not None and binding.scenario_digest != submitted_digest:
        raise AppError(
            409,
            ErrorCode.WORKSPACE_STALE,
            "The submitted scenario does not match the bound scenario digest.",
            field_path="binding.scenario_digest",
        )
    source_digest = binding.source_scenario_digest or saved_digest
    if source_digest != saved_digest:
        raise AppError(
            409,
            ErrorCode.WORKSPACE_STALE,
            "The bound source scenario does not match the saved workspace scenario.",
            field_path="binding.source_scenario_digest",
        )
    if binding.scenario_digest is None and binding.source_scenario_digest is None and submitted_digest != saved_digest:
        raise AppError(
            409,
            ErrorCode.WORKSPACE_STALE,
            "The scenario has unsaved changes; supply its current scenario digest.",
            field_path="binding.scenario_digest",
        )
    return VerifiedBinding(
        workspace_id=stored.id,
        revision=stored.revision,
        spec_digest=stored.content_digest,
        instance_id=binding.instance_id,
        scenario_persisted=submitted_digest == saved_digest,
        source_scenario_digest=saved_digest,
    )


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
    rule_context: RuleEvidenceContext | None = None,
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
        rule_context=rule_context,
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
    binding: VerifiedBinding | None,
    scenario_persisted: bool,
    source_scenario_digest: str,
) -> str:
    registry: Registry = request.app.state.registry
    workspace_id = binding.workspace_id if binding else "0" * 32
    revision = binding.revision if binding else 1
    spec_digest = binding.spec_digest if binding else digest
    instance_id = binding.instance_id if binding else "draft-board"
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
            source_scenario_digest=source_scenario_digest,
            workspace_binding_verified=binding is not None,
            scenario_persisted=scenario_persisted,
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
    request.app.state.evidence_store.put_with_result(record, asdict(assessment))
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
    verified = _verify_binding(request, body.scenario, body.binding)
    digest = scenario_digest(body.scenario)
    reference = _record_evidence(
        request,
        scenario=body.scenario,
        assessment=assessment,
        digest=digest,
        binding=verified,
        scenario_persisted=verified.scenario_persisted if verified else False,
        source_scenario_digest=verified.source_scenario_digest if verified else digest,
    )
    record = request.app.state.evidence_store.get(reference)
    return Envelope(
        data=_assessment_model(
            assessment,
            digest=digest,
            evidence_ref=reference,
            rule_context=record.rule_context,
        ),
        meta=meta(request),
    )


@router.post("/apply", response_model=Envelope[DraftApplyResponse])
def apply(body: DraftApplyRequest, request: Request) -> Envelope[DraftApplyResponse]:
    try:
        current_assessment = assess_scenario(body.scenario)
    except DraftRuleError as error:
        raise AppError(422, ErrorCode.REQUEST_INVALID, error.issues[0].message, field_path="body.scenario") from error
    verified = _verify_binding(request, body.scenario, body.binding)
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
    reference = _record_evidence(
        request,
        scenario=updated,
        assessment=assessment,
        digest=digest,
        binding=verified,
        scenario_persisted=(
            verified.scenario_persisted and digest == scenario_digest(body.scenario) if verified else False
        ),
        source_scenario_digest=verified.source_scenario_digest if verified else digest,
    )
    return Envelope(
        data=DraftApplyResponse(
            scenario=updated,
            assessment=_assessment_model(
                assessment,
                digest=digest,
                evidence_ref=reference,
                rule_context=request.app.state.evidence_store.get(reference).rule_context,
            ),
            command_issues=[_issue_model(issue) for issue in command_issues],
            evidence_ref=reference,
            evidence_classification="hypothetical_scenario",
        ),
        meta=meta(request),
    )


@router.post("/compare", response_model=Envelope[ScenarioComparisonModel])
def compare(body: ScenarioComparisonRequest, request: Request) -> Envelope[ScenarioComparisonModel]:
    try:
        result = compare_scenarios(body.left, body.right)
    except DraftRuleError as error:
        raise AppError(
            422,
            ErrorCode.REQUEST_INVALID,
            error.issues[0].message,
            field_path="body",
        ) from error
    verified: VerifiedBinding | None = None
    if body.binding is not None:
        verified = _verify_binding(request, body.left, body.binding)
        if verified is None or not verified.scenario_persisted:
            raise AppError(
                422,
                ErrorCode.REQUEST_INVALID,
                "Save both scenarios in the bound workspace before saving comparison evidence.",
                field_path="binding.scenario_digest",
            )
        stored = request.app.state.store.get(verified.workspace_id)
        right_saved = next(
            (item for item in stored.spec.scenarios if item.scenario_id == body.right.scenario_id),
            None,
        )
        if right_saved is None or scenario_digest(right_saved) != scenario_digest(body.right):
            raise AppError(
                422,
                ErrorCode.REQUEST_INVALID,
                "The right scenario must be saved in the bound workspace before comparison evidence can be saved.",
                field_path="binding.scenario_digest",
            )
    combined_digest = "sha256:" + hashlib.sha256(f"{result.left.digest}:{result.right.digest}".encode()).hexdigest()
    conflict_games = sum(1 for game in result.games if game.left_conflicts or game.right_conflicts)
    record = EvidenceRecord(
        evidence_ref="",
        classification="hypothetical_scenario",
        data_mode="synthetic",
        synthetic=True,
        metric_id="lol.fearless.scenario-comparison",
        metric_name="Fearless scenario comparison",
        metric_version=1,
        calculation_version=f"{FST_2025_FEARLESS.profile_id}/comparison-1.0.0",
        calculation_definition=(
            "Set differences between two coach-authored scenarios: confirmed and projected locks, "
            "available champions, and coach-pool remainders by team and role. No effectiveness score."
        ),
        unit_of_analysis="One pair of coach-authored scenarios across upcoming games.",
        eligibility_policy=[
            "Both scenarios use the supported FST 2025 profile and synthetic champion catalog.",
            "Only deterministic state differences are reported; no strategic effectiveness is inferred.",
        ],
        dataset_id="coach-authored-scenarios",
        dataset_version=body.left.champion_catalog_version,
        dataset_digest=combined_digest,
        registry_version=request.app.state.registry.version,
        workspace_id=verified.workspace_id if verified else "0" * 32,
        workspace_revision=verified.revision if verified else 1,
        spec_digest=verified.spec_digest if verified else combined_digest,
        instance_id=verified.instance_id if verified else "draft-comparison",
        component_id="draft.selection-board",
        applied_filters=[],
        parameters={
            "left_scenario_id": body.left.scenario_id,
            "right_scenario_id": body.right.scenario_id,
        },
        sample=SampleSummary(
            in_scope_game_count=len(result.games),
            eligible_game_count=len(result.games) - conflict_games,
            excluded_game_count=conflict_games,
            coverage_numerator=len(result.games) - conflict_games,
            coverage_denominator=len(result.games),
            counted_pick_actions=sum(
                1
                for scenario in (body.left, body.right)
                for game in scenario.games
                for selection in game.selections
                if selection.action == "pick"
            ),
            counted_ban_actions=sum(
                1
                for scenario in (body.left, body.right)
                for game in scenario.games
                for selection in game.selections
                if selection.action == "ban"
            ),
            duplicate_records_ignored=0,
            eligible_series_count=1,
            eligible_patches=[],
            first_played_on=None,
            last_played_on=None,
            exclusion_reasons=[],
        ),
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
                ref=f"synthetic://fearless-catalog/{body.left.champion_catalog_version}",
                status="eligible",
                exclusion_reason=None,
            ),
        ],
        source_references_truncated=False,
        limitations=[
            "Coach-authored hypothetical comparison; no historical performance or GRID evidence is used.",
            "Only state differences are reported; strategic effectiveness and win probability are not calculated.",
        ],
        comparison_context=ScenarioComparisonContext(
            left_scenario_id=body.left.scenario_id,
            left_name=body.left.name,
            left_digest=result.left.digest,
            right_scenario_id=body.right.scenario_id,
            right_name=body.right.name,
            right_digest=result.right.digest,
            differing_games=result.differing_games,
            workspace_binding_verified=verified is not None,
            scenario_persisted=bool(verified and verified.scenario_persisted),
            instance_id=verified.instance_id if verified else None,
        ),
    )
    reference = evidence_ref(record.model_dump(mode="json", exclude={"evidence_ref"}))
    record = record.model_copy(update={"evidence_ref": reference})
    response_result = result.model_copy(
        update={
            "evidence_ref": reference,
            "workspace_binding_verified": verified is not None,
            "scenario_persisted": bool(verified and verified.scenario_persisted),
        }
    )
    request.app.state.evidence_store.put_with_result(record, response_result.model_dump(mode="json"))
    return Envelope(
        data=response_result,
        meta=meta(request),
    )
