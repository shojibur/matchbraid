import type {
  DraftAssessment,
  EvidenceClassification,
  QueryResult,
  SavedFinding,
  ScenarioComparison,
} from '@/api/client'

export type FindingCaptureKind = 'analytical' | 'scenario_comparison'
export type FindingCaptureOrigin = 'query' | 'comparison' | 'rule_result'

/** Client-side description of a live evidence record; the server resolves the saved snapshot. */
export interface FindingCapture {
  kind: FindingCaptureKind
  origin: FindingCaptureOrigin
  evidenceRef: string
  workspaceId: string
  instanceId: string
  title: string
  classification: EvidenceClassification
  contextLabel: string
  verified: boolean
}

function queryTitle(result: QueryResult): string {
  switch (result.result.kind) {
    case 'lol.metadata.observed-champion-usage':
      return 'Observed champion usage'
    case 'lol.draft.observed-counts':
      return 'Observed pick and ban counts'
    case 'lol.player.champion-pool':
      return 'Player champion pool'
    case 'lol.team.compositions':
      return 'Observed team compositions'
    case 'lol.opponent.performance':
      return 'Opponent performance'
    case 'lol.side.performance':
      return 'Side performance'
    case 'lol.patch.intelligence':
      return 'Patch intelligence'
    case 'lol.champion-pool.overlap':
      return 'Champion pool overlap'
    case 'val.map.outcome-counts':
      return 'VALORANT map performance'
    case 'val.agent.composition':
      return 'VALORANT agent usage and compositions'
    case 'val.round.side-performance':
      return 'VALORANT attack/defense performance'
    case 'val.opponent.performance':
      return 'VALORANT opponent performance'
    case 'val.round.outcomes':
      return 'VALORANT round outcomes and trends'
    case 'val.first-elimination':
      return 'VALORANT first-elimination patterns'
    case 'val.economy':
      return 'VALORANT economy context'
    case 'val.ability-casts':
      return 'VALORANT ability-cast locations'
    case 'val.operator-events':
      return 'VALORANT operator-related events'
  }
}

export function captureFromQueryResult(result: QueryResult, instanceId?: string): FindingCapture {
  return {
    kind: 'analytical',
    origin: 'query',
    evidenceRef: result.evidence_ref,
    workspaceId: result.workspace_id,
    instanceId: instanceId ?? result.instance_id,
    title: queryTitle(result),
    classification: result.evidence_classification,
    contextLabel: `${result.metric_id} · workspace revision ${result.revision}`,
    verified: true,
  }
}

export function captureFromComparison(
  comparison: ScenarioComparison,
  workspaceId: string,
  instanceId: string,
): FindingCapture {
  return {
    kind: 'scenario_comparison',
    origin: 'comparison',
    evidenceRef: comparison.evidence_ref,
    workspaceId,
    instanceId,
    title: `${comparison.left.name} vs ${comparison.right.name}`,
    classification: comparison.evidence_classification,
    contextLabel: `${comparison.differing_games} differing games · scenario comparison`,
    verified: comparison.workspace_binding_verified && comparison.scenario_persisted,
  }
}

export function captureFromDraftAssessment(
  assessment: DraftAssessment,
  workspaceId: string,
  instanceId: string,
): FindingCapture {
  return {
    kind: 'analytical',
    origin: 'rule_result',
    evidenceRef: assessment.evidence_ref,
    workspaceId,
    instanceId,
    title: 'Draft rule assessment',
    classification: assessment.evidence_classification,
    contextLabel: `Deterministic rule validation · scenario digest ${assessment.scenario_digest}`,
    verified:
      assessment.rule_context?.workspace_binding_verified === true &&
      assessment.rule_context?.scenario_persisted === true,
  }
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null
}

function text(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null
}

function count(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

export interface SnapshotSample {
  eligible: number | null
  inScope: number | null
  excluded: number | null
}

/** Safe, read-only access to the preserved server snapshot, even if its workspace is gone. */
export function snapshotSource(finding: SavedFinding): {
  workspaceId: string | null
  instanceId: string | null
  metricName: string | null
  datasetVersion: string | null
  workspaceRevision: number | null
  specDigest: string | null
  synthetic: boolean
} {
  const evidence = asRecord(finding.snapshot.evidence)
  return {
    workspaceId: text(evidence?.workspace_id),
    instanceId: text(evidence?.instance_id),
    metricName: text(evidence?.metric_name),
    datasetVersion: text(evidence?.dataset_version),
    workspaceRevision: count(evidence?.workspace_revision),
    specDigest: text(evidence?.spec_digest),
    synthetic: evidence?.synthetic === true,
  }
}

export function snapshotRuleProfile(finding: SavedFinding): string | null {
  const evidence = asRecord(finding.snapshot.evidence)
  const rule = asRecord(evidence?.rule_context)
  return text(rule?.rules_profile_id)
}

export function snapshotSample(finding: SavedFinding): SnapshotSample | null {
  const evidence = asRecord(finding.snapshot.evidence)
  const sample = asRecord(evidence?.sample)
  if (!sample) return null
  return {
    eligible: count(sample.eligible_game_count),
    inScope: count(sample.in_scope_game_count),
    excluded: count(sample.excluded_game_count),
  }
}

export function snapshotPreview(finding: SavedFinding): string {
  try {
    return JSON.stringify(finding.snapshot.result, null, 2)
  } catch {
    return 'The saved snapshot cannot be displayed.'
  }
}