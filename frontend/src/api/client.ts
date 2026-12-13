/**
 * Typed API client. All request/response types come from the generated OpenAPI schema
 * (`schema.d.ts`, produced from the FastAPI contract), so the frontend never maintains a
 * second hand-written copy of the backend contract.
 */
import createClient from 'openapi-fetch'

import type { components, paths } from './schema'

type Schemas = components['schemas']
export type GameId = Schemas['Game']['game_id']
export type Game = Schemas['Game']
export type SystemStatus = Schemas['SystemStatus']
export type DatasetStatus = Schemas['DatasetStatus']
export type CapabilityEntry = Schemas['CapabilityEntry']
export type ComponentEntry = Schemas['ComponentEntry']
export type ComponentInstance = Schemas['ComponentInstance']
export type Position = Schemas['Position']
export type Metric = Schemas['Metric']
export type PredefinedToolEntry = Schemas['PredefinedToolEntry']
export type WorkspaceSpec = Schemas['WorkspaceSpec']
export type WorkspaceRecord = Schemas['WorkspaceRecord']
export type WorkspacePage = Schemas['WorkspacePage']
export type WorkspaceSummary = Schemas['WorkspaceSummary']
export type WorkspaceValidation = Schemas['WorkspaceValidation']
export type ValidationIssue = Schemas['ValidationIssue']
export type ValidationStatus = WorkspaceValidation['status']
export type SharedFilter = Schemas['SharedFilter']
export type FilterOption = Schemas['FilterOption']
export type FilterOptions = Schemas['FilterOptions']
export type QueryRequest = Schemas['QueryRequest']
export type QueryResult = Schemas['QueryResult']
export type ChampionCount = Schemas['ChampionCount']
export type TeamChampionUsageRow = Schemas['TeamChampionUsageRow']
export type ChampionUsageResult = Schemas['ChampionUsageResult']
export type SampleSummary = Schemas['SampleSummary']
export type UsageSampleSummary = Schemas['UsageSampleSummary']
export type ValorantSampleSummary = Schemas['ValorantSampleSummary']
export type EvidenceRecord = Schemas['EvidenceRecord']
export type RuleEvidenceContext = Schemas['RuleEvidenceContext']
export type DraftScenario = Schemas['DraftScenario']
export type ScenarioGame = Schemas['ScenarioGame']
export type ScenarioSelection = Schemas['ScenarioSelection']
export type ScenarioPool = Schemas['ScenarioPool']
export type DraftAssessment = Schemas['DraftAssessmentModel']
export type DraftApplyResponse = Schemas['DraftApplyResponse']
export type DraftBinding = Schemas['DraftBinding']
export type DraftCommand = Schemas['DraftApplyRequest']['command']
export type RulesProfile = Schemas['RulesProfileModel']
export type RuleIssue = Schemas['RuleIssueModel']
export type GameAvailability = Schemas['GameAvailabilityModel']
export type PoolAvailability = Schemas['PoolAvailabilityModel']
export type ScenarioComparison = Schemas['ScenarioComparisonModel']
export type ScenarioGameComparison = Schemas['ScenarioGameComparisonModel']
export type ScenarioPoolComparison = Schemas['ScenarioPoolComparisonModel']
export type DraftCatalog = Schemas['CatalogResponse']
export type CatalogChampion = Schemas['CatalogChampionModel']
export type StudioStatus = Schemas['StudioStatus']
export type StudioGenerationRequest = Schemas['StudioGenerationRequest']
export type StudioGenerationResult = Schemas['StudioGenerationResult']
export type StudioUnsupportedReason = Schemas['StudioUnsupportedReason']
export type PreparationSession = Schemas['PreparationSession']
export type PreparationSummary = Schemas['PreparationSummary']
export type PreparationListResponse = Schemas['PreparationListResponse']
export type PreparationCreateRequest = Schemas['PreparationCreateRequest']
export type PreparationUpdateRequest = Schemas['PreparationUpdateRequest']
export type WorkspaceLink = Schemas['WorkspaceLink']
export type WorkspaceLinkRequest = Schemas['WorkspaceLinkRequest']
export type SavedFinding = Schemas['SavedFinding']
export type SavedEvidenceSnapshot = Schemas['SavedEvidenceSnapshot']
export type CoachBrief = Schemas['CoachBrief']
export type CoachObservation = Schemas['CoachObservation']
export type ChecklistItem = Schemas['ChecklistItem']
export type OutstandingQuestion = Schemas['OutstandingQuestion']
export type BriefUpdateRequest = Schemas['BriefUpdateRequest']
export type SaveFindingRequest = Schemas['SaveFindingRequest']
export type FindingNoteRequest = Schemas['FindingNoteRequest']
export type BriefSection = CoachBrief['section_order'][number]
export type EvidenceClassification = SavedFinding['classification']

/** Error codes produced by the client itself when no typed server error is available. */
export type ClientErrorCode = 'NETWORK_UNAVAILABLE' | 'UNEXPECTED_RESPONSE'

/** Normalized error for every failed request: typed server envelope or a client-side category. */
export class ApiError extends Error {
  readonly status: number
  readonly code: Schemas['ErrorCode'] | ClientErrorCode
  readonly requestId: string | null
  readonly fieldPath: string | null
  readonly issues: ValidationIssue[]
  readonly retryable: boolean

  constructor(init: {
    status: number
    code: ApiError['code']
    message: string
    requestId?: string | null
    fieldPath?: string | null
    issues?: ValidationIssue[]
    retryable?: boolean
  }) {
    super(init.message)
    this.name = 'ApiError'
    this.status = init.status
    this.code = init.code
    this.requestId = init.requestId ?? null
    this.fieldPath = init.fieldPath ?? null
    this.issues = init.issues ?? []
    this.retryable = init.retryable ?? false
  }
}

interface FetchResult<T> {
  data?: { data: T }
  error?: unknown
  response: Response
}

function isErrorEnvelope(value: unknown): value is Schemas['ErrorEnvelope'] {
  if (typeof value !== 'object' || value === null || !('error' in value)) return false
  const error = (value as { error: unknown }).error
  return typeof error === 'object' && error !== null && 'code' in error && 'message' in error
}

export async function unwrap<T>(request: Promise<FetchResult<T>>): Promise<T> {
  let result: FetchResult<T>
  try {
    result = await request
  } catch {
    throw new ApiError({
      status: 0,
      code: 'NETWORK_UNAVAILABLE',
      message: 'The MatchBraid API is not reachable.',
      retryable: true,
    })
  }
  const requestId = result.response.headers.get('x-request-id')
  if (result.response.ok && result.data !== undefined && 'data' in result.data) {
    return result.data.data
  }
  if (isErrorEnvelope(result.error)) {
    const { error, meta } = result.error
    throw new ApiError({
      status: result.response.status,
      code: error.code,
      message: error.message,
      requestId: meta.request_id ?? requestId,
      fieldPath: error.field_path,
      issues: error.issues,
      retryable: error.retryable,
    })
  }
  throw new ApiError({
    status: result.response.status,
    code: 'UNEXPECTED_RESPONSE',
    message: 'The API returned an unexpected response.',
    requestId,
  })
}

export function createApi(options: { baseUrl?: string; fetch?: typeof fetch } = {}) {
  const client = createClient<paths>({
    baseUrl: options.baseUrl ?? globalThis.location?.origin ?? 'http://127.0.0.1',
    fetch: options.fetch,
  })
  const game = (value: GameId | undefined) => ({ params: { query: value ? { game: value } : {} } })

  return {
    health: () => unwrap(client.GET('/api/v1/health')),
    systemStatus: () => unwrap(client.GET('/api/v1/system/status')),
    games: () => unwrap(client.GET('/api/v1/games')),
    datasetStatus: (gameId?: GameId) => unwrap(client.GET('/api/v1/datasets/status', game(gameId))),
    capabilities: (gameId?: GameId) => unwrap(client.GET('/api/v1/capabilities', game(gameId))),
    metrics: (gameId?: GameId) => unwrap(client.GET('/api/v1/metrics', game(gameId))),
    components: (gameId?: GameId) => unwrap(client.GET('/api/v1/components', game(gameId))),
    predefinedTools: (gameId?: GameId) => unwrap(client.GET('/api/v1/predefined-tools', game(gameId))),
    listWorkspaces: (query: { game?: GameId; q?: string; cursor?: string } = {}) =>
      unwrap(client.GET('/api/v1/workspaces', { params: { query } })),
    getWorkspace: (id: string) =>
      unwrap(client.GET('/api/v1/workspaces/{workspace_id}', { params: { path: { workspace_id: id } } })),
    createWorkspace: (spec: WorkspaceSpec) => unwrap(client.POST('/api/v1/workspaces', { body: spec })),
    updateWorkspace: (id: string, expectedRevision: number, spec: WorkspaceSpec) =>
      unwrap(
        client.PUT('/api/v1/workspaces/{workspace_id}', {
          params: { path: { workspace_id: id }, query: { expected_revision: expectedRevision } },
          body: spec,
        }),
      ),
    deleteWorkspace: (id: string) =>
      unwrap(client.DELETE('/api/v1/workspaces/{workspace_id}', { params: { path: { workspace_id: id } } })),
    /**
     * Validate any decoded JSON value. The server is the validation authority, so a candidate
     * that does not (yet) match the WorkspaceSpec type is still sent and gets typed issues back.
     */
    validateWorkspace: (candidate: unknown) =>
      unwrap(client.POST('/api/v1/workspaces/validate', { body: candidate as WorkspaceSpec })),
    filterOptions: (gameId?: GameId) => unwrap(client.GET('/api/v1/filter-options', game(gameId))),
    /** Run one component's registered metric; the server re-checks the persisted workspace first. */
    query: (body: QueryRequest) => unwrap(client.POST('/api/v1/queries', { body })),
    evidence: (reference: string) =>
      unwrap(client.GET('/api/v1/evidence/{evidence_ref}', { params: { path: { evidence_ref: reference } } })),
    studioStatus: (sessionId?: string) =>
      unwrap(
        client.GET('/api/v1/studio/status', {
          params: { query: sessionId ? { session_id: sessionId } : {} },
        }),
      ),
    studioManifest: () => unwrap(client.GET('/api/v1/studio/manifest')),
    generateWorkspace: (body: Schemas['StudioGenerationRequest']) =>
      unwrap(client.POST('/api/v1/studio/generate', { body })),
    draftProfile: () => unwrap(client.GET('/api/v1/draft-rules/profile')),
    draftCatalog: () => unwrap(client.GET('/api/v1/draft-rules/catalog')),
    assessDraft: (body: Schemas['DraftAssessmentRequest']) =>
      unwrap(client.POST('/api/v1/draft-rules/assess', { body })),
    compareDrafts: (body: Schemas['ScenarioComparisonRequest']) =>
      unwrap(client.POST('/api/v1/draft-rules/compare', { body })),
    applyDraft: (body: Schemas['DraftApplyRequest']) =>
      unwrap(client.POST('/api/v1/draft-rules/apply', { body })),
    listPreparations: () => unwrap(client.GET('/api/v1/match-preparations')),
    createPreparation: (body: PreparationCreateRequest) =>
      unwrap(client.POST('/api/v1/match-preparations', { body })),
    getPreparation: (id: string) =>
      unwrap(client.GET('/api/v1/match-preparations/{session_id}', { params: { path: { session_id: id } } })),
    updatePreparation: (id: string, body: PreparationUpdateRequest) =>
      unwrap(
        client.PATCH('/api/v1/match-preparations/{session_id}', {
          params: { path: { session_id: id } },
          body,
        }),
      ),
    deletePreparation: (id: string) =>
      unwrap(
        client.DELETE('/api/v1/match-preparations/{session_id}', { params: { path: { session_id: id } } }),
      ),
    getPreparationBrief: (id: string) =>
      unwrap(
        client.GET('/api/v1/match-preparations/{session_id}/brief', {
          params: { path: { session_id: id } },
        }),
      ),
    updatePreparationBrief: (id: string, body: BriefUpdateRequest) =>
      unwrap(
        client.PUT('/api/v1/match-preparations/{session_id}/brief', {
          params: { path: { session_id: id } },
          body,
        }),
      ),
    linkPreparationWorkspace: (sessionId: string, workspaceId: string, body: WorkspaceLinkRequest) =>
      unwrap(
        client.PUT('/api/v1/match-preparations/{session_id}/workspaces/{workspace_id}', {
          params: { path: { session_id: sessionId, workspace_id: workspaceId } },
          body,
        }),
      ),
    unlinkPreparationWorkspace: (sessionId: string, linkId: string, expectedRevision: number) =>
      unwrap(
        client.DELETE('/api/v1/match-preparations/{session_id}/links/{link_id}', {
          params: {
            path: { session_id: sessionId, link_id: linkId },
            query: { expected_revision: expectedRevision },
          },
        }),
      ),
    savePreparationFinding: (sessionId: string, body: SaveFindingRequest) =>
      unwrap(
        client.POST('/api/v1/match-preparations/{session_id}/findings', {
          params: { path: { session_id: sessionId } },
          body,
        }),
      ),
    updatePreparationFinding: (sessionId: string, findingId: string, body: FindingNoteRequest) =>
      unwrap(
        client.PATCH('/api/v1/match-preparations/{session_id}/findings/{finding_id}', {
          params: { path: { session_id: sessionId, finding_id: findingId } },
          body,
        }),
      ),
    deletePreparationFinding: (sessionId: string, findingId: string, expectedRevision: number) =>
      unwrap(
        client.DELETE('/api/v1/match-preparations/{session_id}/findings/{finding_id}', {
          params: {
            path: { session_id: sessionId, finding_id: findingId },
            query: { expected_revision: expectedRevision },
          },
        }),
      ),
  }
}

export type Api = ReturnType<typeof createApi>

export const api: Api = createApi()
