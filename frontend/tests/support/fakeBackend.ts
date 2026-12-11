/** Independently authored synthetic API responses for component and client tests. No GRID data. */
import { createApi, type WorkspaceRecord, type WorkspaceSpec, type WorkspaceValidation } from '@/api/client'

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
    const handler = routes[key]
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
