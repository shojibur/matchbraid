/** Independently authored synthetic API responses for component and client tests. No GRID data. */
import {
  createApi,
  type ChampionCount,
  type DraftApplyResponse,
  type DraftAssessment,
  type CoachBrief,
  type DraftCatalog,
  type DraftCommand,
  type DraftScenario,
  type EvidenceRecord,
  type QueryRequest,
  type PreparationCreateRequest,
  type PreparationSession,
  type PreparationSummary,
  type PreparationUpdateRequest,
  type FindingNoteRequest,
  type SaveFindingRequest,
  type WorkspaceLinkRequest,
  type QueryResult,
  type RuleIssue,
  type SavedFinding,
  type StudioGenerationResult,
  type StudioStatus,
  type RulesProfile,
  type TeamChampionUsageRow,
  type WorkspaceLink,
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

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function matchesRoute(pattern: string, method: string, pathname: string): boolean {
  const separator = pattern.indexOf(' ')
  if (separator < 0 || pattern.slice(0, separator) !== method) return false
  const routePath = pattern.slice(separator + 1)
  const source = routePath
    .split('/')
    .map((segment) => (segment === '*' ? '[^/]+' : escapeRegExp(segment)))
    .join('/')
  return new RegExp(`^${source}$`).test(pathname)
}

export function fakeApi(routes: Record<string, Handler>) {
  const calls: Request[] = []
  const fetchImpl = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const request = input instanceof Request ? input : new Request(input, init)
    calls.push(request.clone())
    const url = new URL(request.url)
    const key = `${request.method} ${url.pathname}`
    // `*` matches one path segment, so nested and opaque routes can share a stateful fake.
    const handler =
      routes[key] ?? Object.entries(routes).find(([pattern]) => matchesRoute(pattern, request.method, url.pathname))?.[1]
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
    data_mode: 'synthetic',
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
    metric_name:
      result.result.kind === 'lol.metadata.observed-champion-usage'
        ? 'Observed champion usage'
        : 'Observed champion pick and ban counts',
    metric_version: 1,
    calculation_version: result.calculation_version,
    calculation_definition:
      result.result.kind === 'lol.metadata.observed-champion-usage'
        ? 'Count distinct eligible completed games per team/champion with an active roster assignment.'
        : 'Synthetic test definition.',
    unit_of_analysis:
      result.result.kind === 'lol.metadata.observed-champion-usage'
        ? 'One team/champion roster observation.'
        : 'One draft action.',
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
    limitations:
      result.result.kind === 'lol.metadata.observed-champion-usage'
        ? ['Historical bans and draft order are unavailable.']
        : ['Synthetic test limitation.'],
  }
}


export const draftProfile: RulesProfile = {
  profile_id: 'lol-fst-2025-fearless-v1',
  name: 'FST 2025 Fearless Draft',
  source_title: 'FST 2025 Primer — Fearless Draft',
  source_url: 'https://lolesports.com/en-AU/news/fst-2025-primer',
  applicability: '2025 First Stand Tournament only; not a universal tournament profile',
  standard_bans_per_team: 5,
  picks_per_team: 5,
}

const championNames = [
  'Aster',
  'Bastion',
  'Cinder',
  'Duskwake',
  'Ember',
  'Fathom',
  'Gale',
  'Harbor',
  'Iris',
  'Jolt',
  'Kestrel',
  'Lumen',
  'Mistral',
  'Nimbus',
  'Onyx',
  'Pike',
  'Quarry',
  'Rook',
  'Sable',
  'Talon',
  'Umber',
  'Vesper',
  'Warden',
  'Yarrow',
  'Zenith',
  'Alder',
  'Brine',
  'Cairn',
  'Drift',
  'Elder',
  'Flint',
  'Grove',
  'Haven',
  'Ivory',
  'Juniper',
  'Kindle',
  'Lark',
  'Meadow',
  'North',
  'Orchid',
  'Aegis',
  'Briar',
  'Cobalt',
  'Dawn',
  'Fable',
  'Glade',
  'Harrow',
  'Ivy',
  'Jade',
  'Kite',
  'Lagoon',
  'Morrow',
  'Nectar',
  'Opal',
  'Prairie',
  'Quill',
  'Ridge',
  'Solace',
  'Thorn',
  'Unity',
  'Vale',
  'Willow',
  'Xenon',
  'Yonder',
  'Zephyr',
  'Arc',
  'Brook',
  'Cliff',
  'Dune',
  'Everest',
  'Frost',
  'Hearth',
  'Isle',
  'Jet',
  'Kelp',
  'Lyric',
  'Moss',
  'Nova',
  'Summit',
  'Torrent',
]

export const draftCatalog: DraftCatalog = {
  catalog_version: 'synthetic-fearless-champions-v1',
  synthetic: true,
  champions: championNames.map((name, index) => ({
    champion_id: `synthetic-fearless-${String(index + 1).padStart(2, '0')}`,
    name: `${name} (synthetic)`,
  })),
}

export const fearlessScenario: DraftScenario = {
  scenario_id: 'baseline',
  name: 'Baseline',
  rules_profile_id: draftProfile.profile_id,
  champion_catalog_version: draftCatalog.catalog_version,
  best_of: 3,
  team_ids: ['coach-team-a', 'coach-team-b'],
  games: [1, 2, 3].map((number) => ({
    game_id: `game-${number}`,
    game_number: number,
    status: 'hypothetical',
    blue_team_id: 'coach-team-a',
    red_team_id: 'coach-team-b',
    selections: [],
  })),
  pools: [],
}

export const fearlessSpec: WorkspaceSpec = {
  schema_version: 1,
  workspace: {
    id: null,
    title: 'Fearless Draft Lab',
    description: 'Plan coach-authored best-of-series drafts.',
    game: 'lol',
    revision: 1,
    origin: { kind: 'predefined_tool', template_id: null },
  },
  data_requirements: {
    capabilities: ['CAP-RULE-001', 'CAP-RULE-002', 'CAP-RULE-003', 'CAP-RULE-004', 'CAP-RULE-005', 'CAP-RULE-007'],
    metrics: [],
    coverage_policy: 'require_all',
  },
  layout: { columns: 12, row_height: 24, gap: 16 },
  components: [
    {
      instance_id: 'draft-board',
      component_id: 'draft.selection-board',
      component_version: 1,
      metric_id: null,
      parameters: {
        best_of: 3,
        rules_profile_id: draftProfile.profile_id,
        champion_catalog_version: draftCatalog.catalog_version,
        pool_source: 'coach_authored',
      },
      position: { x: 0, y: 0, w: 8, h: 14 },
      required_capabilities: ['CAP-RULE-001', 'CAP-RULE-002', 'CAP-RULE-003', 'CAP-RULE-004', 'CAP-RULE-005', 'CAP-RULE-007'],
      evidence_policy: {
        required: true,
        allowed_classifications: [
          'deterministic_rule_validation',
          'coach_authored_observation',
          'hypothetical_scenario',
          'insufficient_evidence',
        ],
      },
    },
    {
      instance_id: 'draft-validation',
      component_id: 'draft.validation-summary',
      component_version: 1,
      metric_id: null,
      parameters: { show_rule_sources: true },
      position: { x: 8, y: 0, w: 4, h: 14 },
      required_capabilities: ['CAP-RULE-001', 'CAP-RULE-003', 'CAP-RULE-004', 'CAP-RULE-007'],
      evidence_policy: {
        required: true,
        allowed_classifications: [
          'deterministic_rule_validation',
          'coach_authored_observation',
          'hypothetical_scenario',
          'insufficient_evidence',
        ],
      },
    },
  ],
  shared_filters: [],
  interactions: [],
  evidence_references: [],
  scenarios: [fearlessScenario],
}

export const metadataUsageSpec: WorkspaceSpec = {
  ...syntheticSpec,
  workspace: {
    ...syntheticSpec.workspace,
    id: null,
    title: 'Metadata Champion Usage',
    description: 'Inspect synthetic metadata-observed champion usage.',
  },
  data_requirements: {
    capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
    metrics: ['lol.metadata.observed-champion-usage.v1'],
    coverage_policy: 'require_all',
  },
  components: [
    {
      ...syntheticSpec.components[0]!,
      instance_id: 'usage-chart',
      metric_id: 'lol.metadata.observed-champion-usage.v1',
      parameters: { measure: 'count', split_by: ['observed_game'] },
      required_capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
    },
    {
      ...syntheticSpec.components[1]!,
      instance_id: 'usage-table',
      metric_id: 'lol.metadata.observed-champion-usage.v1',
      parameters: { sort: 'count_desc', show_sample_status: true },
      required_capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
    },
  ],
  shared_filters: [
    { filter_id: 'opponent', kind: 'team', label: 'Team', default: null, component_scope: ['usage-chart', 'usage-table'] },
    { filter_id: 'patch', kind: 'patch', label: 'Patch', default: null, component_scope: ['usage-chart', 'usage-table'] },
  ],
  interactions: [
    {
      interaction_id: 'opponent-filter',
      source_filter_id: 'opponent',
      event: 'filter.changed',
      targets: ['usage-chart', 'usage-table'],
      action: 'requery',
    },
    {
      interaction_id: 'patch-filter',
      source_filter_id: 'patch',
      event: 'filter.changed',
      targets: ['usage-chart', 'usage-table'],
      action: 'requery',
    },
  ],
}

export const predefinedToolEntries = [
  {
    tool_id: 'lol-opponent-pick-ban-explorer',
    title: 'Opponent Pick & Ban Explorer',
    description: 'Observed synthetic pick and ban counts.',
    game: 'lol',
    validation_status: 'ready',
    spec: pickBanSpec,
  },
  {
    tool_id: 'fearless-draft-lab',
    title: 'Fearless Draft Lab',
    description: 'Plan coach-authored best-of-series drafts.',
    game: 'lol',
    validation_status: 'ready',
    spec: fearlessSpec,
  },
  {
    tool_id: 'lol-metadata-usage-explorer',
    title: 'Metadata Champion Usage',
    description: 'Observed champion usage from synthetic roster metadata.',
    game: 'lol',
    validation_status: 'ready',
    spec: metadataUsageSpec,
  },
]

export const metadataRows: TeamChampionUsageRow[] = [
  {
    team_id: 'syn-aurora',
    team_name: 'Aurora (synthetic)',
    champion_id: 'syn-ch-01',
    champion_name: 'Aegis (synthetic)',
    observed_game_count: 4,
  },
  {
    team_id: 'syn-basalt',
    team_name: 'Basalt (synthetic)',
    champion_id: 'syn-ch-02',
    champion_name: 'Bramble (synthetic)',
    observed_game_count: 2,
  },
]

export function metadataQueryResultFor(request: QueryRequest): QueryResult {
  const team = request.filters?.opponent ?? null
  const rows = team ? metadataRows.filter((row) => row.team_id === team) : metadataRows
  const eligible = team === 'syn-unknown' ? 0 : 3
  return {
    status: eligible === 0 ? 'no_eligible_games' : 'ok',
    data_mode: 'synthetic',
    synthetic: true,
    workspace_id: request.workspace_id,
    revision: request.revision,
    spec_digest: request.spec_digest,
    instance_id: request.instance_id,
    component_id: request.instance_id === 'usage-chart' ? 'chart.distribution' : 'table.data',
    metric_id: 'lol.metadata.observed-champion-usage.v1',
    metric_version: 1,
    calculation_version: 'test/1',
    dataset_version: 'synthetic-test-v1',
    applied_filters: [
      { filter_id: 'opponent', kind: 'team', label: 'Team', value: team, value_label: team && `Label ${team}` },
      {
        filter_id: 'patch',
        kind: 'patch',
        label: 'Patch',
        value: request.filters?.patch ?? null,
        value_label: request.filters?.patch ?? null,
      },
    ],
    result: {
      kind: 'lol.metadata.observed-champion-usage',
      series: ['observed_game'],
      sort: 'count_desc',
      rows,
      sample: {
        in_scope_game_count: 5,
        eligible_game_count: eligible,
        excluded_game_count: 2,
        coverage_numerator: eligible,
        coverage_denominator: 5,
        counted_roster_observations: rows.reduce((sum, row) => sum + row.observed_game_count, 0),
        duplicate_records_ignored: 1,
        eligible_series_count: 2,
        eligible_patches: ['syn-1.1'],
        first_played_on: '2026-01-05',
        last_played_on: '2026-01-06',
        exclusion_reasons: [
          { code: 'roster_incomplete', game_count: 2, description: 'The roster is incomplete.' },
        ],
      },
    },
    evidence_ref: evidenceRefFor(request),
    evidence_classification: eligible === 0 ? 'insufficient_evidence' : 'verified_derived_calculation',
  }
}

export function draftAssessmentFor(scenario: DraftScenario): DraftAssessment {
  return {
    valid: true,
    issues: [],
    games: scenario.games.map((game) => ({
      game_id: game.game_id,
      game_number: game.game_number,
      confirmed_fearless_champion_ids: [],
      projected_fearless_champion_ids: [],
      unavailable_champion_ids: [],
      available_champion_ids: draftCatalog.champions.map((champion) => champion.champion_id),
      pools: [],
    })),
    rules_profile: draftProfile,
    scenario_digest: 'sha256:' + 'a'.repeat(64),
    evidence_ref: 'ev_draft_assessment',
    evidence_classification: 'hypothetical_scenario',
  }
}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

function issue(code: string, message: string, extra: Partial<RuleIssue> = {}): RuleIssue {
  return { code, message, game_id: null, team_id: null, champion_id: null, projected: false, ...extra }
}

export function assessFake(scenario: DraftScenario): DraftAssessment {
  const issues: RuleIssue[] = []
  const confirmed = new Set<string>()
  const projected = new Set<string>()
  const games = scenario.games.map((game) => {
    for (const id of confirmed) projected.delete(id)
    const confirmedNow = [...confirmed].sort()
    const projectedNow = [...projected].sort()
    const used = new Set(game.selections!.map((selection) => selection.champion_id))
    const unavailable = new Set([...confirmedNow, ...projectedNow, ...used])
    const seen = new Set<string>()
    const counts: Record<string, { pick: number; ban: number }> = {}
    for (const teamId of scenario.team_ids) counts[teamId] = { pick: 0, ban: 0 }
    for (const selection of game.selections!) {
      counts[selection.team_id]![selection.action] += 1
      if (seen.has(selection.champion_id)) {
        issues.push(
          issue('duplicate_champion_in_game', 'A champion cannot be selected more than once in the same game.', {
            game_id: game.game_id,
            team_id: selection.team_id,
            champion_id: selection.champion_id,
          }),
        )
      }
      seen.add(selection.champion_id)
      if (confirmed.has(selection.champion_id)) {
        issues.push(
          issue('fearless_champion_unavailable', 'This champion was used in a completed earlier game.', {
            game_id: game.game_id,
            team_id: selection.team_id,
            champion_id: selection.champion_id,
          }),
        )
      } else if (projected.has(selection.champion_id)) {
        issues.push(
          issue('projected_fearless_champion_unavailable', 'This champion is projected as a Fearless lock.', {
            game_id: game.game_id,
            team_id: selection.team_id,
            champion_id: selection.champion_id,
            projected: true,
          }),
        )
      }
    }
    for (const teamId of scenario.team_ids) {
      const teamCounts = counts[teamId]!
      if (teamCounts.pick > 5) {
        issues.push(issue('too_many_picks', 'A team cannot lock more than five picks in one game.', { game_id: game.game_id, team_id: teamId }))
      }
      if (teamCounts.ban > 5) {
        issues.push(
          issue('too_many_standard_bans', 'A team cannot lock more than five standard bans in one game.', {
            game_id: game.game_id,
            team_id: teamId,
          }),
        )
      }
      if (game.status === 'completed' && (teamCounts.pick !== 5 || teamCounts.ban !== 5)) {
        issues.push(
          issue('completed_game_incomplete', 'A completed game requires five picks and five standard bans per team.', {
            game_id: game.game_id,
            team_id: teamId,
          }),
        )
      }
    }
    const pools = (scenario.pools ?? []).map((pool) => {
      const remaining = pool.champion_ids.filter((id) => !unavailable.has(id))
      return {
        team_id: pool.team_id,
        role: pool.role,
        champion_ids: [...pool.champion_ids],
        remaining_champion_ids: remaining,
        depleted: remaining.length === 0,
        source: pool.source,
      }
    })
    if (game.status === 'completed') {
      for (const selection of game.selections!) if (selection.action === 'pick') confirmed.add(selection.champion_id)
    } else {
      for (const selection of game.selections!) if (selection.action === 'pick') projected.add(selection.champion_id)
    }
    return {
      game_id: game.game_id,
      game_number: game.game_number,
      confirmed_fearless_champion_ids: confirmedNow,
      projected_fearless_champion_ids: projectedNow,
      unavailable_champion_ids: [...unavailable].sort(),
      available_champion_ids: draftCatalog.champions
        .map((item) => item.champion_id)
        .filter((id) => !unavailable.has(id)),
      pools,
    }
  })
  return {
    ...draftAssessmentFor(scenario),
    valid: issues.length === 0,
    issues,
    games,
    scenario_digest: 'sha256:' + 'b'.repeat(64),
    evidence_ref: 'ev_draft_test',
  }
}

export function applyFake(scenario: DraftScenario, command: DraftCommand): DraftApplyResponse {
  const next = clone(scenario)
  let commandIssues: RuleIssue[] = []
  const currentAssessment = assessFake(scenario)
  const gameIndex = 'game_id' in command ? next.games.findIndex((game) => game.game_id === command.game_id) : -1

  if (command.type === 'reset_plan') {
    next.games = next.games.map((game) => ({ ...game, status: 'hypothetical', selections: [] }))
  } else if (command.type === 'set_pools') {
    next.pools = clone(command.pools)
  } else if (command.type === 'reopen_latest_completed') {
    const index = next.games.map((game) => game.status).lastIndexOf('completed')
    if (index < 0) commandIssues = [issue('no_completed_game', 'There is no completed game to reopen.')]
    else next.games[index]!.status = 'hypothetical'
  } else if (gameIndex < 0) {
    commandIssues = [issue('game_not_found', 'The requested game is not in this plan.', { game_id: command.game_id })]
  } else {
    const game = next.games[gameIndex]!
    if (command.type === 'add_selection') {
      if (game.status === 'completed') {
        commandIssues = [issue('completed_game_locked', 'Completed games are immutable.', { game_id: game.game_id })]
      } else {
        const availability = currentAssessment.games[gameIndex]!
        if (availability.confirmed_fearless_champion_ids.includes(command.champion_id)) {
          commandIssues = [
            issue('fearless_champion_unavailable', 'This champion is locked by a completed earlier game.', {
              game_id: game.game_id,
              team_id: command.team_id,
              champion_id: command.champion_id,
            }),
          ]
        } else if (availability.projected_fearless_champion_ids.includes(command.champion_id)) {
          commandIssues = [
            issue('projected_fearless_champion_unavailable', 'This champion is projected as locked.', {
              game_id: game.game_id,
              team_id: command.team_id,
              champion_id: command.champion_id,
              projected: true,
            }),
          ]
        } else if (game.selections!.some((selection) => selection.champion_id === command.champion_id)) {
          commandIssues = [
            issue('duplicate_champion_in_game', 'The champion is already selected in this game.', {
              game_id: game.game_id,
              team_id: command.team_id,
              champion_id: command.champion_id,
            }),
          ]
        } else {
          const count = game.selections!.filter(
            (selection) => selection.team_id === command.team_id && selection.action === command.action,
          ).length
          const limit = command.action === 'pick' ? 5 : 5
          if (count >= limit) {
            commandIssues = [
              issue(
                command.action === 'pick' ? 'too_many_picks' : 'too_many_standard_bans',
                'The team has reached its selection limit for this action.',
                { game_id: game.game_id, team_id: command.team_id },
              ),
            ]
          }
        }
        if (commandIssues.length === 0) {
          const suffix = game.selections!.length + 1
          game.selections!.push({
            selection_id: `${game.game_id}:${command.team_id}:${command.action}:${command.champion_id}:${suffix}`,
            team_id: command.team_id,
            action: command.action,
            champion_id: command.champion_id,
            role: command.action === 'pick' ? command.role : null,
          })
        }
      }
    } else if (command.type === 'remove_selection') {
      if (game.status === 'completed') {
        commandIssues = [issue('completed_game_locked', 'Completed games are immutable.', { game_id: game.game_id })]
      } else {
        const remaining = game.selections!.filter((selection) => selection.selection_id !== command.selection_id)
        if (remaining.length === game.selections!.length) {
          commandIssues = [issue('selection_not_found', 'The requested selection is not in this game.', { game_id: game.game_id })]
        } else game.selections = remaining
      }
    } else if (command.type === 'clear_game') {
      if (game.status === 'completed') {
        commandIssues = [issue('completed_game_locked', 'Completed games are immutable.', { game_id: game.game_id })]
      } else game.selections = []
    } else if (command.type === 'mark_completed') {
      if (game.status === 'completed') {
        // no-op, matching the backend
      } else if (next.games.slice(0, gameIndex).some((item) => item.status !== 'completed')) {
        commandIssues = [
          issue('prior_game_not_completed', 'Complete earlier games before completing this one.', { game_id: game.game_id }),
        ]
      } else {
        for (const teamId of scenario.team_ids) {
          const picks = game.selections!.filter((s) => s.team_id === teamId && s.action === 'pick').length
          const bans = game.selections!.filter((s) => s.team_id === teamId && s.action === 'ban').length
          if (picks !== 5 || bans !== 5) {
            commandIssues = [
              issue('completed_game_incomplete', 'A completed game requires five picks and five standard bans per team.', {
                game_id: game.game_id,
                team_id: teamId,
              }),
            ]
          }
        }
        if (commandIssues.length === 0) game.status = 'completed'
      }
    }
  }

  const changed = commandIssues.length === 0
  return {
    scenario: changed ? next : clone(scenario),
    assessment: changed ? assessFake(next) : currentAssessment,
    command_issues: commandIssues,
    evidence_ref: 'ev_draft_test',
    evidence_classification: 'hypothetical_scenario',
  }
}

export function draftBackend(initial: DraftScenario = fearlessScenario) {
  let current = clone(initial)
  const fake = fakeApi({
    'GET /api/v1/draft-rules/profile': () => envelope(draftProfile),
    'GET /api/v1/draft-rules/catalog': () => envelope(draftCatalog),
    'POST /api/v1/draft-rules/assess': async (request) => {
      const body = (await request.json()) as { scenario: DraftScenario }
      current = clone(body.scenario)
      return envelope(assessFake(current))
    },
    'POST /api/v1/draft-rules/apply': async (request) => {
      const body = (await request.json()) as { scenario: DraftScenario; command: DraftCommand }
      current = clone(body.scenario)
      return envelope(applyFake(current, body.command))
    },
    'POST /api/v1/draft-rules/compare': async (request) => {
      const body = (await request.json()) as { left: DraftScenario; right: DraftScenario }
      const leftPicks = body.left.games[0]?.selections?.filter((item) => item.action === 'pick') ?? []
      const rightPicks = body.right.games[0]?.selections?.filter((item) => item.action === 'pick') ?? []
      return envelope({
        left: {
          scenario_id: body.left.scenario_id,
          name: body.left.name,
          digest: 'sha256:' + 'a'.repeat(64),
        },
        right: {
          scenario_id: body.right.scenario_id,
          name: body.right.name,
          digest: 'sha256:' + 'b'.repeat(64),
        },
        games: [
          {
            game_number: 2,
            left_game_id: 'game-2',
            right_game_id: 'game-2',
            left_status: 'hypothetical',
            right_status: 'hypothetical',
            confirmed_locks_only_left: [],
            confirmed_locks_only_right: [],
            projected_locks_only_left: leftPicks.map((item) => item.champion_id),
            projected_locks_only_right: rightPicks.map((item) => item.champion_id),
            available_only_left: [],
            available_only_right: [],
            pools: [],
            left_conflicts: [],
            right_conflicts: [],
          },
        ],
        left_issue_count: 0,
        right_issue_count: 0,
        differing_games: 1,
        workspace_binding_verified: true,
        scenario_persisted: true,
        evidence_ref: 'ev_comparison_synthetic',
        evidence_classification: 'hypothetical_scenario',
      })
    },
  })
  return { ...fake, current: () => current }
}


export function syntheticRecord(overrides: Partial<WorkspaceRecord> = {}): WorkspaceRecord {
  return {
    id: 'a'.repeat(32),
    revision: 1,
    schema_version: 1,
    data_mode: 'synthetic',
    content_digest: 'sha256:synthetic-digest-value',
    created_at: '2026-01-01T00:00:00.000000Z',
    updated_at: '2026-01-01T00:00:00.000000Z',
    spec: { ...syntheticSpec, workspace: { ...syntheticSpec.workspace, id: 'a'.repeat(32) } },
    validation: unavailableValidation(),
    ...overrides,
  }
}

export const studioStatus: StudioStatus = {
  enabled: true,
  provider: 'deterministic-test',
  provider_type: 'simulation',
  model: 'deterministic-test-v1',
  reason: 'simulation_test_provider',
  manifest_version: 'sha256:' + '0'.repeat(64),
  limits: {
    max_intent_chars: 4000,
    max_output_bytes: 262144,
    timeout_seconds: 20,
    max_output_tokens: 4096,
    max_requests_per_session: 20,
    max_tokens_per_session: 50000,
  },
  usage: { request_count: 0, prompt_tokens: 0, completion_tokens: 0 },
  session_usage: null,
  privacy_notice:
    'Do not paste restricted records, credentials, or private scenario content into prompts.',
}

export const studioCandidateSpec: WorkspaceSpec = {
  schema_version: 1,
  workspace: {
    id: null,
    title: 'Studio Champion Usage',
    description: 'Synthetic generated workspace for champion usage.',
    game: 'lol',
    revision: 1,
    origin: { kind: 'ai_generated', template_id: null },
  },
  data_requirements: {
    capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
    metrics: ['lol.metadata.observed-champion-usage.v1'],
    coverage_policy: 'require_all',
  },
  layout: { columns: 12, row_height: 24, gap: 16 },
  components: [
    {
      instance_id: 'usage-chart',
      component_id: 'chart.distribution',
      component_version: 1,
      metric_id: 'lol.metadata.observed-champion-usage.v1',
      parameters: { measure: 'count', split_by: ['observed_game'] },
      position: { x: 0, y: 0, w: 8, h: 10 },
      required_capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
      evidence_policy: { required: true, allowed_classifications: ['verified_derived_calculation', 'insufficient_evidence'] },
    },
    {
      instance_id: 'usage-table',
      component_id: 'table.data',
      component_version: 1,
      metric_id: 'lol.metadata.observed-champion-usage.v1',
      parameters: { sort: 'count_desc', show_sample_status: true },
      position: { x: 8, y: 0, w: 4, h: 10 },
      required_capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
      evidence_policy: { required: true, allowed_classifications: ['verified_derived_calculation', 'insufficient_evidence'] },
    },
  ],
  shared_filters: [
    { filter_id: 'opponent', kind: 'team', label: 'Team', default: null, component_scope: ['usage-chart', 'usage-table'] },
    { filter_id: 'patch', kind: 'patch', label: 'Patch', default: null, component_scope: ['usage-chart', 'usage-table'] },
  ],
  interactions: [
    { interaction_id: 'opponent-requery', source_filter_id: 'opponent', event: 'filter.changed', targets: ['usage-chart', 'usage-table'], action: 'requery' },
    { interaction_id: 'patch-requery', source_filter_id: 'patch', event: 'filter.changed', targets: ['usage-chart', 'usage-table'], action: 'requery' },
  ],
  evidence_references: [],
  scenarios: [],
}

export function studioGenerationFor(intent: string, baseSpec?: WorkspaceSpec): StudioGenerationResult {
  const lowered = intent.toLowerCase()
  if (lowered.includes('historical ban') || lowered.includes('draft order')) {
    return {
      status: 'unsupported',
      candidate: null,
      validation: null,
      unsupported_reasons: [
        {
          code: 'historical_bans_unavailable',
          message: 'Historical bans and draft order are not validated for real data.',
          missing_capability: 'CAP-LOL-006',
        },
      ],
      provider: 'deterministic-test',
      model: 'deterministic-test-v1',
      game: 'lol',
      manifest_version: studioStatus.manifest_version,
      usage: { prompt_tokens: 120, completion_tokens: 80, total_tokens: 200 },
      warnings: [],
      privacy_notice: studioStatus.privacy_notice,
    }
  }
  const candidate = JSON.parse(JSON.stringify(baseSpec ?? studioCandidateSpec)) as WorkspaceSpec
  if (baseSpec) {
    candidate.workspace = { ...candidate.workspace, title: `${candidate.workspace.title} — revised` }
    const table = candidate.components.find((component) => component.component_id === 'table.data')
    if (table) table.parameters = { ...table.parameters, sort: 'count_asc' }
  }
  return {
    status: 'candidate',
    candidate,
    validation: readyValidation(candidate),
    unsupported_reasons: [],
    provider: 'deterministic-test',
    model: 'deterministic-test-v1',
    game: 'lol',
    manifest_version: studioStatus.manifest_version,
    usage: { prompt_tokens: 120, completion_tokens: 80, total_tokens: 200 },
    warnings: [],
    privacy_notice: studioStatus.privacy_notice,
  }
}

export function studioRoutes() {
  return {
    'GET /api/v1/studio/status': () => envelope(studioStatus),
    'GET /api/v1/studio/manifest': () => envelope({ data_mode: 'synthetic', real_grid_enabled: false, metrics: [], components: [] }),
    'POST /api/v1/studio/generate': async (request: Request) => {
      const body = (await request.json()) as { intent: string; base_spec?: WorkspaceSpec }
      return envelope(studioGenerationFor(body.intent, body.base_spec))
    },
    'GET /api/v1/components': () =>
      envelope([
        { component_id: 'chart.distribution', version: 1, name: 'Distribution chart', games: ['lol'], metric_mode: 'required', filter_kinds: ['team', 'patch'], evidence_classifications: ['verified_derived_calculation'], availability: { synthetic: 'available', grid: 'unverified', metadata: 'available' }, parameter_schema: {} },
        { component_id: 'table.data', version: 1, name: 'Data table', games: ['lol'], metric_mode: 'required', filter_kinds: ['team', 'patch'], evidence_classifications: ['verified_derived_calculation'], availability: { synthetic: 'available', grid: 'unverified', metadata: 'available' }, parameter_schema: {} },
      ]),
    'POST /api/v1/workspaces/validate': async (request: Request) => {
      const spec = (await request.json()) as WorkspaceSpec
      return envelope(readyValidation(spec))
    },
    'POST /api/v1/workspaces': async (request: Request) => {
      const spec = (await request.json()) as WorkspaceSpec
      return envelope(
        {
          id: 'c'.repeat(32),
          revision: 1,
          schema_version: 1,
          content_digest: 'sha256:' + 'd'.repeat(64),
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
          spec: { ...spec, workspace: { ...spec.workspace, id: 'c'.repeat(32) } },
          validation: readyValidation(spec),
        },
        201,
      )
    },
  }
}

export function coachBriefFixture(overrides: Partial<CoachBrief> = {}): CoachBrief {
  return {
    title: 'Coach Brief',
    summary: '',
    opponent_tendencies: '',
    risks: '',
    tactical_plans: '',
    training_priorities: '',
    strategy_notes: '',
    drill_notes: '',
    observations: [],
    discussion_points: [],
    checklist: [],
    outstanding_questions: [],
    section_order: ['context', 'findings', 'comparisons', 'observations', 'plans', 'checklist', 'questions'],
    ...overrides,
  }
}

export function savedFindingFixture(overrides: Partial<SavedFinding> = {}): SavedFinding {
  return {
    finding_id: 'f'.repeat(32),
    evidence_ref: 'ev_syntheticfinding1',
    kind: 'analytical',
    title: 'Observed champion usage',
    classification: 'verified_derived_calculation',
    note: '',
    snapshot_digest: 'sha256:' + 'd'.repeat(64),
    snapshot: {
      schema_version: 1,
      captured_at: '2026-01-01T00:00:00.000000Z',
      evidence: {
        metric_name: 'Observed champion usage',
        workspace_id: 'a'.repeat(32),
        instance_id: 'usage-table',
        dataset_version: 'synthetic-test-v1',
        synthetic: true,
        sample: {
          eligible_game_count: 3,
          in_scope_game_count: 5,
          excluded_game_count: 2,
        },
      },
      result: {
        kind: 'lol.metadata.observed-champion-usage',
        rows: [{ team_id: 'syn-a', champion_id: 'syn-ch-01', observed_game_count: 3 }],
      },
    },
    created_at: '2026-01-01T00:00:00.000000Z',
    ...overrides,
  }
}

export function preparationSessionFixture(overrides: Partial<PreparationSession> = {}): PreparationSession {
  return {
    schema_version: 1,
    session_id: '1'.repeat(32),
    revision: 1,
    data_mode: 'synthetic',
    game: 'lol',
    our_team: 'Synthetic Us',
    opponent: 'Synthetic Opponent',
    planned_match_date: '2026-02-01',
    best_of: 3,
    title: 'Synthetic Preparation',
    coach_notes: '',
    drill_links: [],
    strategy_links: [],
    historical_period: 'Unavailable',
    tournament_context: 'Unavailable',
    objectives: [],
    status: 'draft',
    workspace_links: [],
    findings: [],
    brief: coachBriefFixture(),
    created_at: '2026-01-01T00:00:00.000000Z',
    updated_at: '2026-01-01T00:00:00.000000Z',
    ...overrides,
  }
}

export interface PreparationEvidenceFixture {
  title?: string
  classification?: SavedFinding['classification']
  kind?: SavedFinding['kind']
  evidence: Record<string, unknown>
  result: Record<string, unknown>
}

export interface PreparationBackendOptions {
  sessions?: PreparationSession[]
  workspaces?: WorkspaceRecord[]
  evidence?: Record<string, PreparationEvidenceFixture>
  extraRoutes?: Record<string, Handler>
}

function cloneValue<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

function summaryFromRecord(record: WorkspaceRecord) {
  return {
    id: record.id,
    revision: record.revision,
    title: record.spec.workspace.title,
    game: record.spec.workspace.game,
    data_mode: record.data_mode,
    origin_kind: record.spec.workspace.origin.kind,
    validation_status: record.validation.status,
    content_digest: record.content_digest,
    created_at: record.created_at,
    updated_at: record.updated_at,
  }
}

export function preparationBackend(options: PreparationBackendOptions = {}) {
  let sessions = cloneValue(options.sessions ?? [preparationSessionFixture()])
  const workspaces = cloneValue(options.workspaces ?? [])
  const evidence = options.evidence ?? {}
  let counter = 1
  const nextId = () => (counter++).toString(16).padStart(32, '0')
  const now = () => '2026-01-02T00:00:00.000000Z'

  function summaryOf(session: PreparationSession): PreparationSummary {
    return {
      session_id: session.session_id,
      revision: session.revision,
      data_mode: session.data_mode,
      game: session.game,
      title: session.title,
      our_team: session.our_team,
      opponent: session.opponent,
      planned_match_date: session.planned_match_date,
      best_of: session.best_of,
      status: session.status,
      updated_at: session.updated_at,
      drill_links: session.drill_links,
      strategy_links: session.strategy_links,
    }
  }

  function sessionAt(id: string): PreparationSession | undefined {
    return sessions.find((item) => item.session_id === id)
  }

  function revisionError(): Response {
    return errorEnvelope('REVISION_CONFLICT', 'The preparation session changed since it was opened. Reload and retry.', 409)
  }

  function notFound(): Response {
    return errorEnvelope('MATCH_PREPARATION_NOT_FOUND', 'The match preparation session was not found.', 404)
  }

  function checkRevision(session: PreparationSession, expected: number): Response | null {
    return session.revision === expected ? null : revisionError()
  }

  function save(next: PreparationSession): PreparationSession {
    const index = sessions.findIndex((item) => item.session_id === next.session_id)
    if (index >= 0) sessions[index] = next
    else sessions.push(next)
    return cloneValue(next)
  }

  function pathParts(request: Request): string[] {
    return new URL(request.url).pathname.split('/').filter(Boolean)
  }

  const fake = fakeApi({
    'GET /api/v1/drills': () => envelope({ items: [] }),
    'GET /api/v1/playbook': () => envelope({ items: [] }),
    'GET /api/v1/match-preparations': () => {
      const items = [...sessions]
        .sort((left, right) => right.updated_at.localeCompare(left.updated_at))
        .map(summaryOf)
      return envelope({ items })
    },
    'POST /api/v1/match-preparations': async (request) => {
      const body = (await request.json()) as PreparationCreateRequest
      const timestamp = now()
      const session = preparationSessionFixture({
        ...body,
        session_id: nextId(),
        revision: 1,
        status: 'draft',
        brief: coachBriefFixture(),
        workspace_links: [],
        findings: [],
        created_at: timestamp,
        updated_at: timestamp,
      })
      save(session)
      return envelope(cloneValue(session), 201)
    },
    'GET /api/v1/match-preparations/*': (request) => {
      const session = sessionAt(pathParts(request)[3] ?? '')
      return session ? envelope(cloneValue(session)) : notFound()
    },
    'PATCH /api/v1/match-preparations/*': async (request) => {
      const session = sessionAt(pathParts(request)[3] ?? '')
      if (!session) return notFound()
      const body = (await request.json()) as PreparationUpdateRequest
      const conflict = checkRevision(session, body.expected_revision)
      if (conflict) return conflict
      const changes = Object.fromEntries(
        Object.entries(body).filter(([key, value]) => key !== 'expected_revision' && value !== null && value !== undefined),
      )
      const updated = save({
        ...session,
        ...changes,
        revision: session.revision + 1,
        updated_at: now(),
      })
      return envelope(updated)
    },
    'DELETE /api/v1/match-preparations/*': (request) => {
      const id = pathParts(request)[3] ?? ''
      if (!sessionAt(id)) return notFound()
      sessions = sessions.filter((item) => item.session_id !== id)
      return envelope({ deleted: true })
    },
    'GET /api/v1/match-preparations/*/brief': (request) => {
      const session = sessionAt(pathParts(request)[3] ?? '')
      return session ? envelope(cloneValue(session)) : notFound()
    },
    'PUT /api/v1/match-preparations/*/brief': async (request) => {
      const session = sessionAt(pathParts(request)[3] ?? '')
      if (!session) return notFound()
      const body = (await request.json()) as { expected_revision: number; brief: CoachBrief }
      const conflict = checkRevision(session, body.expected_revision)
      if (conflict) return conflict
      const updated = save({
        ...session,
        brief: cloneValue(body.brief),
        revision: session.revision + 1,
        updated_at: now(),
      })
      return envelope(updated)
    },
    'PUT /api/v1/match-preparations/*/workspaces/*': async (request) => {
      const parts = pathParts(request)
      const session = sessionAt(parts[3] ?? '')
      if (!session) return notFound()
      const workspaceId = parts[5] ?? ''
      const body = (await request.json()) as WorkspaceLinkRequest
      if (body.workspace_id !== workspaceId) {
        return errorEnvelope('REQUEST_INVALID', 'The path and body workspace IDs must match.', 422)
      }
      const conflict = checkRevision(session, body.expected_revision)
      if (conflict) return conflict
      const workspace = workspaces.find((item) => item.id === workspaceId)
      if (!workspace) return errorEnvelope('WORKSPACE_NOT_FOUND', 'The workspace was not found.', 404)
      if (workspace.spec.workspace.game !== session.game) {
        return errorEnvelope('PREPARATION_CONFLICT', 'Preparation conflict: workspace game mismatch.', 409)
      }
      const scenarioId = body.scenario_id ?? null
      if (scenarioId && !(workspace.spec.scenarios ?? []).some((item) => item.scenario_id === scenarioId)) {
        return errorEnvelope('PREPARATION_CONFLICT', 'Preparation conflict: scenario not found.', 409)
      }
      if (session.workspace_links.some((link) => link.workspace_id === workspaceId && link.scenario_id === scenarioId)) {
        return errorEnvelope('PREPARATION_CONFLICT', 'Preparation conflict: workspace already linked.', 409)
      }
      const link: WorkspaceLink = {
        link_id: nextId(),
        workspace_id: workspaceId,
        role: body.role,
        title: workspace.spec.workspace.title,
        revision: workspace.revision,
        spec_digest: workspace.content_digest,
        scenario_id: scenarioId,
        scenario_digest: scenarioId ? 'sha256:' + 'a'.repeat(64) : null,
        stale: false,
        created_at: now(),
      }
      const updated = save({
        ...session,
        workspace_links: [...session.workspace_links, link],
        revision: session.revision + 1,
        updated_at: now(),
      })
      return envelope(updated)
    },
    'DELETE /api/v1/match-preparations/*/links/*': (request) => {
      const parts = pathParts(request)
      const session = sessionAt(parts[3] ?? '')
      if (!session) return notFound()
      const expected = Number(new URL(request.url).searchParams.get('expected_revision'))
      const conflict = checkRevision(session, expected)
      if (conflict) return conflict
      const linkId = parts[5] ?? ''
      if (!session.workspace_links.some((link) => link.link_id === linkId)) {
        return errorEnvelope('PREPARATION_CONFLICT', 'Preparation conflict: workspace link not found.', 409)
      }
      const updated = save({
        ...session,
        workspace_links: session.workspace_links.filter((link) => link.link_id !== linkId),
        revision: session.revision + 1,
        updated_at: now(),
      })
      return envelope(updated)
    },
    'POST /api/v1/match-preparations/*/findings': async (request) => {
      const parts = pathParts(request)
      const session = sessionAt(parts[3] ?? '')
      if (!session) return notFound()
      const body = (await request.json()) as SaveFindingRequest
      const conflict = checkRevision(session, body.expected_revision)
      if (conflict) return conflict
      if (!session.workspace_links.some((link) => link.workspace_id === body.workspace_id)) {
        return errorEnvelope('PREPARATION_CONFLICT', 'Preparation conflict: workspace not linked.', 409)
      }
      const fixture = evidence[body.evidence_ref]
      const fallbackEvidence = {
        metric_name: 'Observed champion pick and ban counts',
        workspace_id: body.workspace_id,
        instance_id: body.instance_id,
        dataset_version: 'synthetic-test-v1',
        synthetic: true,
        sample: { eligible_game_count: 3, in_scope_game_count: 5, excluded_game_count: 2 },
      }
      const finding: SavedFinding = {
        finding_id: nextId(),
        evidence_ref: body.evidence_ref,
        kind: fixture?.kind ?? 'analytical',
        title: fixture?.title ?? 'Observed champion pick and ban counts',
        classification: fixture?.classification ?? 'verified_derived_calculation',
        note: body.note,
        snapshot_digest: 'sha256:' + 'd'.repeat(64),
        snapshot: {
          schema_version: 1,
          captured_at: now(),
          evidence: cloneValue(fixture?.evidence ?? fallbackEvidence),
          result: cloneValue(fixture?.result ?? { rows: [] }),
        },
        created_at: now(),
      }
      const updated = save({
        ...session,
        findings: [...session.findings, finding],
        revision: session.revision + 1,
        updated_at: now(),
      })
      return envelope(updated)
    },
    'PATCH /api/v1/match-preparations/*/findings/*': async (request) => {
      const parts = pathParts(request)
      const session = sessionAt(parts[3] ?? '')
      if (!session) return notFound()
      const body = (await request.json()) as FindingNoteRequest
      const conflict = checkRevision(session, body.expected_revision)
      if (conflict) return conflict
      const findingId = parts[5] ?? ''
      if (!session.findings.some((finding) => finding.finding_id === findingId)) {
        return errorEnvelope('SAVED_FINDING_NOT_FOUND', 'The saved finding was not found.', 404)
      }
      const updated = save({
        ...session,
        findings: session.findings.map((finding) =>
          finding.finding_id === findingId ? { ...finding, note: body.note } : finding,
        ),
        revision: session.revision + 1,
        updated_at: now(),
      })
      return envelope(updated)
    },
    'DELETE /api/v1/match-preparations/*/findings/*': (request) => {
      const parts = pathParts(request)
      const session = sessionAt(parts[3] ?? '')
      if (!session) return notFound()
      const expected = Number(new URL(request.url).searchParams.get('expected_revision'))
      const conflict = checkRevision(session, expected)
      if (conflict) return conflict
      const findingId = parts[5] ?? ''
      if (!session.findings.some((finding) => finding.finding_id === findingId)) {
        return errorEnvelope('SAVED_FINDING_NOT_FOUND', 'The saved finding was not found.', 404)
      }
      const updated = save({
        ...session,
        findings: session.findings.filter((finding) => finding.finding_id !== findingId),
        revision: session.revision + 1,
        updated_at: now(),
      })
      return envelope(updated)
    },
    'GET /api/v1/workspaces': () =>
      envelope({ items: workspaces.map(summaryFromRecord), next_cursor: null }),
    ...(options.extraRoutes ?? {}),
  })

  return { ...fake, sessions: () => cloneValue(sessions), session: (id: string) => cloneValue(sessionAt(id)) }
}
