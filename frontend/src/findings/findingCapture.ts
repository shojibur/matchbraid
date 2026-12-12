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
}

export function captureFromQueryResult(result: QueryResult, instanceId?: string): FindingCapture {
  const usage = result.result.kind === 'lol.metadata.observed-champion-usage'
  return {
    kind: 'analytical',
    origin: 'query',
    evidenceRef: result.evidence_ref,
    workspaceId: result.workspace_id,
    instanceId: instanceId ?? result.instance_id,
    title: usage ? 'Observed champion usage' : 'Observed pick and ban counts',
    classification: result.evidence_classification,
    contextLabel: `${result.metric_id} · workspace revision ${result.revision}`,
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
    classification: 'deterministic_rule_validation',
    contextLabel: `Deterministic rule validation · scenario digest ${assessment.scenario_digest}`,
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
  synthetic: boolean
} {
  const evidence = asRecord(finding.snapshot.evidence)
  return {
    workspaceId: text(evidence?.workspace_id),
    instanceId: text(evidence?.instance_id),
    metricName: text(evidence?.metric_name),
    datasetVersion: text(evidence?.dataset_version),
    synthetic: evidence?.synthetic === true,
  }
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