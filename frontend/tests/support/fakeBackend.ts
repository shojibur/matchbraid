/** Independently authored synthetic API responses for component and client tests. No GRID data. */
import {
  createApi,
  type ChampionCount,
  type EvidenceRecord,
  type QueryRequest,
  type QueryResult,
  type WorkspaceRecord,
  type WorkspaceSpec,
  type WorkspaceValidation,
} from '@/api/client'

type Handler = (request: Request) => Response | Promise<Response>

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json', 'x-request-id': 'synthetic-request-1' },
  })
}

export function envelope(data: unknown, status = 200): Response {
  return json({ data, meta: { request_id: 'synthetic-request-1' } }, status)
}

export function errorEnvelope(code: string, message: string, status: number, issues: unknown[] = []): Response {
  return json(
    { error: { code, message, retryable: false, field_path: null, issues }, meta: { request_id: 'synthetic-request-2' } },
    status,
  )
}

export function fakeApi(routes: Record<string, Handler>) {
  const calls: Request[] = []
  const fetchImpl = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const request = input instanceof Request ? input : new Request(input, init)
    calls.push(request.clone())
    const url = new URL(request.url)
    const key = `${request.method} ${url.pathname}`
    // `METHOD /prefix/*` routes match any single trailing path segment (for opaque references).
    const wildcard = `${request.method} ${url.pathname.slice(0, url.pathname.lastIndexOf('/'))}/*`
    const handler = routes[key] ?? routes[wildcard]
    return handler ? handler(request) : errorEnvelope('NOT_FOUND', 'Not found', 404)
  }
  return { api: createApi({ baseUrl: 'http://synthetic.test', fetch: fetchImpl as typeof fetch }), calls }
}

export const syntheticSpec: WorkspaceSpec = {
  schema_version: 1,
  workspace: {
    id: null,
    title: 'Synthetic Explorer',
    description: 'Synthetic test workspace.',
    game: 'lol',
    revision: 1,
    origin: { kind: 'predefined_tool', template_id: null },
  },
  data_requirements: { capabilities: ['CAP-LOL-003'], metrics: ['lol.draft.observed-counts.v1'], coverage_policy: 'require_all' },
  layout: { columns: 12, row_height: 24, gap: 16 },
  components: [
    {
      instance_id: 'counts',
      component_id: 'chart.distribution',
      component_version: 1,
      metric_id: 'lol.draft.observed-counts.v1',
      parameters: { measure: 'count', split_by: ['pick'] },
      position: { x: 0, y: 0, w: 8, h: 10 },
      required_capabilities: ['CAP-LOL-003'],
      evidence_policy: { required: true, allowed_classifications: ['directly_observed_event'] },
    },
    {
      instance_id: 'table',
      component_id: 'table.data',
      component_version: 1,
      metric_id: 'lol.draft.observed-counts.v1',
      parameters: {},
      position: { x: 8, y: 0, w: 4, h: 10 },
      required_capabilities: ['CAP-LOL-003'],
      evidence_policy: { required: true, allowed_classifications: ['directly_observed_event'] },
    },
  ],
  shared_filters: [],
  interactions: [],
  evidence_references: [],
}

export function unavailableValidation(): WorkspaceValidation {
  return {
    status: 'unavailable',
    spec_digest: 'sha256:synthetic',
    schema_version: 1,
    registry_version: 'm1.1',
    data_mode: 'synthetic',
    dataset_status: 'not_configured',
    dataset_version: null,
    issues: [
      {
        code: 'COMPONENT_UNAVAILABLE',
        severity: 'unavailable',
        field_path: 'components[0].component_id',
        reference_id: 'chart.distribution',
        message: 'The component is registered but not available in the active data mode.',
      },
    ],
    components: [
      { instance_id: 'counts', status: 'unavailable', executable: false },
      { instance_id: 'table', status: 'unavailable', executable: false },
    ],
  }
}

/** A pick/ban workspace with two metric components, two shared filters, and two requery interactions. */
export const pickBanSpec: WorkspaceSpec = {
  ...syntheticSpec,
  workspace: { ...syntheticSpec.workspace, id: 'b'.repeat(32), title: 'Synthetic Pick/Ban' },
  components: [
    { ...syntheticSpec.components[0]!, parameters: { measure: 'count', split_by: ['pick', 'ban'] } },
    { ...syntheticSpec.components[1]!, parameters: { sort: 'count_desc' } },
  ],
  shared_filters: [
    { filter_id: 'opponent', kind: 'team', label: 'Opponent', default: null, component_scope: ['counts', 'table'] },
    { filter_id: 'patch', kind: 'patch', label: 'Patch', default: null, component_scope: ['counts', 'table'] },
  ],
  interactions: [
    { interaction_id: 'opponent-filter', source_filter_id: 'opponent', event: 'filter.changed', targets: ['counts', 'table'], action: 'requery' },
    { interaction_id: 'patch-filter', source_filter_id: 'patch', event: 'filter.changed', targets: ['counts', 'table'], action: 'requery' },
  ],
}

export function readyValidation(spec: WorkspaceSpec = pickBanSpec): WorkspaceValidation {
  return {
    ...unavailableValidation(),
    status: 'ready',
    dataset_status: 'partial',
    dataset_version: 'synthetic-test-v1',
    issues: [],
    components: spec.components.map((item) => ({ instance_id: item.instance_id, status: 'available', executable: true })),
  }
}

export function pickBanRecord(overrides: Partial<WorkspaceRecord> = {}): WorkspaceRecord {
  return {
    id: 'b'.repeat(32),
    revision: 3,
    schema_version: 1,
    content_digest: 'sha256:' + 'c'.repeat(64),
    created_at: '2026-01-01T00:00:00.000000Z',
    updated_at: '2026-01-01T00:00:00.000000Z',
    spec: pickBanSpec,
    validation: readyValidation(),
    ...overrides,
  }
}

export const filterOptionsResponse = [
  {
    game: 'lol',
    dataset_status: 'partial',
    dataset_version: 'synthetic-test-v1',
    synthetic: true,
    options: {
      team: [
        { value: 'syn-a', label: 'Team A (synthetic)' },
        { value: 'syn-b', label: 'Team B (synthetic)' },
      ],
      patch: [{ value: 'syn-1.1', label: 'syn-1.1' }],
    },
  },
]

/** Independently authored rows per opponent filter value (no GRID data). */
export const rowsByOpponent: Record<string, ChampionCount[]> = {
  all: [
    { champion_id: 'syn-ch-01', champion_name: 'Alpha (synthetic)', pick_count: 4, ban_count: 2 },
    { champion_id: 'syn-ch-02', champion_name: 'Bravo (synthetic)', pick_count: 1, ban_count: 0 },
  ],
  'syn-a': [{ champion_id: 'syn-ch-03', champion_name: 'Charlie (synthetic)', pick_count: 3, ban_count: 1 }],
  'syn-b': [],
}

export function evidenceRefFor(request: QueryRequest): string {
  const key = `${request.instance_id}:${request.filters?.opponent ?? 'all'}:${request.filters?.patch ?? 'all'}`
  let hash = 0
  for (const char of key) hash = (hash * 31 + char.charCodeAt(0)) >>> 0
  return `ev_${hash.toString(16).padStart(8, '0').repeat(5)}`
}

export function queryResultFor(request: QueryRequest): QueryResult {
  const opponent = request.filters?.opponent ?? null
  const rows = rowsByOpponent[opponent ?? 'all'] ?? []
  const eligible = opponent === 'syn-b' ? 0 : rows.length + 1
  return {
    status: eligible === 0 ? 'no_eligible_games' : 'ok',
    data_mode: 'synthetic',
    synthetic: true,
    workspace_id: request.workspace_id,
    revision: request.revision,
    spec_digest: request.spec_digest,
    instance_id: request.instance_id,
    component_id: request.instance_id === 'counts' ? 'chart.distribution' : 'table.data',
    metric_id: 'lol.draft.observed-counts.v1',
    metric_version: 1,
    calculation_version: 'test/1',
    dataset_version: 'synthetic-test-v1',
    applied_filters: [
      { filter_id: 'opponent', kind: 'team', label: 'Opponent', value: opponent, value_label: opponent && `Label ${opponent}` },
      { filter_id: 'patch', kind: 'patch', label: 'Patch', value: request.filters?.patch ?? null, value_label: request.filters?.patch ?? null },
    ],
    result: {
      kind: 'lol.draft.observed-counts',
      series: ['pick', 'ban'],
      sort: 'count_desc',
      rows,
      sample: {
        in_scope_game_count: eligible + 2,
        eligible_game_count: eligible,
        excluded_game_count: 2,
        coverage_numerator: eligible,
        coverage_denominator: eligible + 2,
        counted_pick_actions: rows.reduce((sum, row) => sum + row.pick_count, 0),
        counted_ban_actions: rows.reduce((sum, row) => sum + row.ban_count, 0),
        duplicate_records_ignored: 0,
        eligible_series_count: eligible,
        eligible_patches: eligible ? ['syn-1.1'] : [],
        first_played_on: eligible ? '2026-01-05' : null,
        last_played_on: eligible ? '2026-01-06' : null,
        exclusion_reasons: [{ code: 'session_invalid', game_count: 2, description: 'The game session is marked invalid.' }],
      },
    },
    evidence_ref: evidenceRefFor(request),
    evidence_classification: eligible === 0 ? 'insufficient_evidence' : 'verified_derived_calculation',
  }
}

export function evidenceFor(result: QueryResult): EvidenceRecord {
  return {
    evidence_ref: result.evidence_ref,
    classification: result.evidence_classification,
    data_mode: 'synthetic',
    synthetic: true,
    metric_id: result.metric_id,
    metric_name: 'Observed champion pick and ban counts',
    metric_version: 1,
    calculation_version: result.calculation_version,
    calculation_definition: 'Synthetic test definition.',
    unit_of_analysis: 'One draft action.',
    eligibility_policy: ['Synthetic test policy.'],
    dataset_id: 'synthetic-test',
    dataset_version: result.dataset_version,
    dataset_digest: 'sha256:' + 'd'.repeat(64),
    registry_version: 'm2.0',
    workspace_id: result.workspace_id,
    workspace_revision: result.revision,
    spec_digest: result.spec_digest,
    instance_id: result.instance_id,
    component_id: result.component_id,
    applied_filters: result.applied_filters,
    parameters: {},
    sample: result.result.sample,
    source_references: [{ ref: 'synthetic://test/games/g1', status: 'eligible', exclusion_reason: null }],
    source_references_truncated: false,
    limitations: ['Synthetic test limitation.'],
  }
}

export function syntheticRecord(overrides: Partial<WorkspaceRecord> = {}): WorkspaceRecord {
  return {
    id: 'a'.repeat(32),
    revision: 1,
    schema_version: 1,
    content_digest: 'sha256:synthetic-digest-value',
    created_at: '2026-01-01T00:00:00.000000Z',
    updated_at: '2026-01-01T00:00:00.000000Z',
    spec: { ...syntheticSpec, workspace: { ...syntheticSpec.workspace, id: 'a'.repeat(32) } },
    validation: unavailableValidation(),
    ...overrides,
  }
}
