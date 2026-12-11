import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it } from 'vitest'
import { ref } from 'vue'
import { createMemoryHistory } from 'vue-router'

import { useWorkspaceQueries } from '@/analytics/useWorkspaceQueries'
import type { QueryRequest, QueryResult, WorkspaceRecord } from '@/api/client'
import { apiKey } from '@/api/inject'
import DataTable from '@/components/analytics/DataTable.vue'
import DistributionChart from '@/components/analytics/DistributionChart.vue'
import { createAppRouter } from '@/router'
import WorkspaceView from '@/views/WorkspaceView.vue'

import {
  envelope,
  errorEnvelope,
  evidenceFor,
  fakeApi,
  filterOptionsResponse,
  pickBanRecord,
  pickBanSpec,
  queryResultFor,
  readyValidation,
  unavailableValidation,
} from './support/fakeBackend'

const instance = pickBanSpec.components[0]!

function workspaceBackend(record: WorkspaceRecord = pickBanRecord()) {
  const results = new Map<string, QueryResult>()
  const fake = fakeApi({
    [`GET /api/v1/workspaces/${record.id}`]: () => envelope(record),
    [`PUT /api/v1/workspaces/${record.id}`]: async (request) => {
      const spec = (await request.json()) as WorkspaceRecord['spec']
      return envelope({ ...record, revision: record.revision + 1, content_digest: 'sha256:' + 'e'.repeat(64), spec })
    },
    'GET /api/v1/components': () =>
      envelope([
        { component_id: 'chart.distribution', name: 'Distribution chart' },
        { component_id: 'table.data', name: 'Data table' },
      ]),
    'GET /api/v1/filter-options': () => envelope(filterOptionsResponse),
    'POST /api/v1/queries': async (request) => {
      const result = queryResultFor((await request.json()) as QueryRequest)
      results.set(result.evidence_ref, result)
      return envelope(result)
    },
    // Evidence resolves only references the fake query endpoint actually returned.
    'GET /api/v1/evidence/*': (request) => {
      const result = results.get(new URL(request.url).pathname.split('/').pop()!)
      return result ? envelope(evidenceFor(result)) : errorEnvelope('EVIDENCE_NOT_FOUND', 'Not found', 404)
    },
  })
  return { ...fake, results }
}

async function mountWorkspace(record: WorkspaceRecord = pickBanRecord()) {
  const backend = workspaceBackend(record)
  const api = backend.api
  const router = createAppRouter(createMemoryHistory())
  await router.push(`/workspaces/${record.id}`)
  const wrapper = mount(WorkspaceView, {
    props: { id: record.id },
    global: { plugins: [createPinia(), router], provide: { [apiKey]: api } },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, ...backend }
}

async function queryBodies(calls: Request[]): Promise<QueryRequest[]> {
  return Promise.all(
    calls.filter((call) => new URL(call.url).pathname === '/api/v1/queries').map(async (call) => (await call.clone().json()) as QueryRequest),
  )
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((done) => (resolve = done))
  return { promise, resolve }
}

describe('Pick/ban analytical workspace', () => {
  it('renders the chart and the table from the backend result with matching counts', async () => {
    const { wrapper, calls } = await mountWorkspace()
    const bodies = await queryBodies(calls)
    expect(bodies.map((body) => body.instance_id).sort()).toEqual(['counts', 'table'])
    expect(bodies[0]).toMatchObject({ workspace_id: 'b'.repeat(32), revision: 3, spec_digest: 'sha256:' + 'c'.repeat(64) })

    const chart = wrapper.get('[data-testid="distribution-chart"]')
    const table = wrapper.get('[data-testid="data-table"]')
    const alphaChart = chart.get('[data-champion-id="syn-ch-01"]')
    expect(alphaChart.get('[data-series="pick"]').text()).toBe('Picks 4')
    expect(alphaChart.get('[data-series="ban"]').text()).toBe('Bans 2')
    const alphaRow = table.get('[data-champion-id="syn-ch-01"]')
    expect(alphaRow.get('[data-column="pick"]').text()).toBe('4')
    expect(alphaRow.get('[data-column="ban"]').text()).toBe('2')
    expect(chart.attributes('aria-labelledby')).toBeTruthy()
    const summaries = wrapper.findAll('[data-testid="sample-summary"]').map((item) => item.text())
    expect(summaries).toHaveLength(2)
    expect(summaries[0]).toBe(summaries[1])
    expect(summaries[0]).toContain('Synthetic')
    expect(summaries[0]).toContain('3 eligible of 5 games in scope')
    wrapper.unmount()
  })

  it('propagates a shared filter change to every targeted component', async () => {
    const { wrapper, calls } = await mountWorkspace()
    calls.length = 0
    await wrapper.get('[data-testid="filter-opponent"]').setValue('syn-a')
    await flushPromises()

    const bodies = await queryBodies(calls)
    expect(bodies.map((body) => body.instance_id).sort()).toEqual(['counts', 'table'])
    expect(bodies.every((body) => body.filters?.opponent === 'syn-a' && body.filters?.patch === null)).toBe(true)
    expect(wrapper.get('[data-testid="distribution-chart"]').text()).toContain('Charlie (synthetic)')
    expect(wrapper.get('[data-testid="data-table"]').text()).toContain('Charlie (synthetic)')
    expect(wrapper.get('[data-testid="data-table"]').text()).not.toContain('Alpha (synthetic)')
    expect(wrapper.get('[data-testid="save-filters"]').attributes('disabled')).toBeUndefined()

    calls.length = 0
    await wrapper.get('[data-testid="reset-filters"]').trigger('click')
    await flushPromises()
    expect((await queryBodies(calls)).every((body) => body.filters?.opponent === null)).toBe(true)
    expect(wrapper.get('[data-testid="data-table"]').text()).toContain('Alpha (synthetic)')
    wrapper.unmount()
  })

  it('saves the active filters as spec defaults through a revisioned update and re-queries', async () => {
    const { wrapper, calls } = await mountWorkspace()
    await wrapper.get('[data-testid="filter-opponent"]').setValue('syn-a')
    await flushPromises()
    calls.length = 0
    await wrapper.get('[data-testid="save-filters"]').trigger('click')
    await flushPromises()

    const put = calls.find((call) => call.method === 'PUT')!
    expect(new URL(put.url).searchParams.get('expected_revision')).toBe('3')
    const saved = (await put.clone().json()) as WorkspaceRecord['spec']
    expect(saved.shared_filters.map((item) => [item.filter_id, item.default])).toEqual([
      ['opponent', 'syn-a'],
      ['patch', null],
    ])
    expect(wrapper.get('[data-testid="filters-saved"]').text()).toBe('Filters saved as revision 4.')
    const bodies = await queryBodies(calls)
    expect(bodies.every((body) => body.revision === 4 && body.filters?.opponent === 'syn-a')).toBe(true)
    expect(bodies.map((body) => body.instance_id).sort()).toEqual(['counts', 'table'])
    wrapper.unmount()
  })

  it('distinguishes no eligible games from a valid count', async () => {
    const { wrapper } = await mountWorkspace()
    await wrapper.get('[data-testid="filter-opponent"]').setValue('syn-b')
    await flushPromises()
    expect(wrapper.findAll('[data-testid="no-eligible-games"]')).toHaveLength(2)
    expect(wrapper.text()).toContain('All 2 games in scope were excluded')
    expect(wrapper.find('[data-testid="distribution-chart"]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('opens the evidence drawer for the exact executed query', async () => {
    const { wrapper, calls } = await mountWorkspace()
    await wrapper.get('[data-testid="filter-opponent"]').setValue('syn-a')
    await flushPromises()
    calls.length = 0
    await wrapper.get('[data-testid="evidence-button-counts"]').trigger('click')
    await flushPromises()
    const executed = queryResultFor({
      workspace_id: 'b'.repeat(32),
      revision: 3,
      spec_digest: 'sha256:' + 'c'.repeat(64),
      instance_id: 'counts',
      filters: { opponent: 'syn-a', patch: null },
    })
    expect(calls.map((call) => new URL(call.url).pathname)).toEqual([`/api/v1/evidence/${executed.evidence_ref}`])

    const drawer = wrapper.get('[data-testid="evidence-drawer"]')
    expect(drawer.attributes('role')).toBe('dialog')
    expect(drawer.get('[data-filter-id="opponent"]').text()).toBe('Label syn-a')
    expect(drawer.get('[data-filter-id="patch"]').text()).toBe('All')
    expect(drawer.get('[data-field="eligible"]').text()).toBe('2')
    expect(drawer.get('[data-field="excluded"]').text()).toBe('2')
    expect(drawer.get('[data-testid="evidence-classification"]').text()).toBe('Verified derived calculation')
    expect(drawer.text()).toContain('Synthetic data')
    expect(drawer.text()).toContain('synthetic://test/games/g1')
    expect(drawer.get('[data-testid="evidence-exclusions"]').text()).toContain('session_invalid')

    await wrapper.get('[data-testid="close-evidence"]').trigger('click')
    expect(wrapper.find('[data-testid="evidence-drawer"]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('never executes components the backend did not authorize', async () => {
    const blocked = pickBanRecord({
      validation: {
        ...unavailableValidation(),
        components: [
          { instance_id: 'counts', status: 'available', executable: false },
          { instance_id: 'table', status: 'unavailable', executable: false },
        ],
      },
    })
    const { wrapper, calls } = await mountWorkspace(blocked)
    expect(await queryBodies(calls)).toEqual([])
    expect(wrapper.get('[data-instance-id="counts"]').attributes('data-state')).toBe('blocked_by_policy')
    expect(wrapper.get('[data-testid="filter-opponent"]').attributes('disabled')).toBeDefined()
    wrapper.unmount()
  })
})

describe('useWorkspaceQueries', () => {
  it('drops an older response that resolves after a newer one', async () => {
    const pending: Array<{ request: QueryRequest; done: ReturnType<typeof deferred<QueryResult>> }> = []
    const api = {
      query: (request: QueryRequest) => {
        const done = deferred<QueryResult>()
        pending.push({ request, done })
        return done.promise
      },
    } as unknown as Parameters<typeof useWorkspaceQueries>[0]
    const spec = { ...pickBanSpec, components: [pickBanSpec.components[0]!] }
    const record = ref<WorkspaceRecord | null>(pickBanRecord({ spec, validation: readyValidation(spec) }))
    const queries = useWorkspaceQueries(api, record)

    void queries.setFilter('opponent', 'syn-a') // newer request supersedes the initial one
    expect(pending.map((item) => item.request.filters?.opponent)).toEqual([null, 'syn-a'])
    expect(queries.states.value.counts?.status).toBe('loading')

    pending[1]!.done.resolve(queryResultFor(pending[1]!.request))
    await flushPromises()
    pending[0]!.done.resolve(queryResultFor(pending[0]!.request))
    await flushPromises()

    const state = queries.states.value.counts
    expect(state?.status).toBe('ready')
    expect(state?.status === 'ready' && state.result.applied_filters[0]!.value).toBe('syn-a')
  })

  it('clears the previous result while loading and on error', async () => {
    let fail = false
    const api = {
      query: async (request: QueryRequest) => {
        if (fail) throw new Error('synthetic failure')
        return queryResultFor(request)
      },
    } as unknown as Parameters<typeof useWorkspaceQueries>[0]
    const spec = { ...pickBanSpec, components: [pickBanSpec.components[0]!] }
    const record = ref<WorkspaceRecord | null>(pickBanRecord({ spec, validation: readyValidation(spec) }))
    const queries = useWorkspaceQueries(api, record)
    await flushPromises()
    expect(queries.states.value.counts?.status).toBe('ready')

    fail = true
    const running = queries.setFilter('patch', 'syn-1.1')
    expect(queries.states.value.counts).toEqual({ status: 'loading', result: null, error: null })
    await running
    expect(queries.states.value.counts?.status).toBe('error')
    expect(queries.states.value.counts?.result).toBeNull()
  })

  it('does not query when the workspace is not executable', async () => {
    let called = 0
    const api = {
      query: async () => {
        called += 1
        throw new Error('must not run')
      },
    } as unknown as Parameters<typeof useWorkspaceQueries>[0]
    const record = ref<WorkspaceRecord | null>(pickBanRecord({ validation: unavailableValidation() }))
    const queries = useWorkspaceQueries(api, record)
    await queries.setFilter('opponent', 'syn-a')
    await queries.reset()
    expect(called).toBe(0)
    expect(queries.executable.value).toEqual([])
  })
})

describe('analytical renderer states', () => {
  it('shows loading, error, and empty-observation states without stale values', () => {
    const loading = mount(DistributionChart, { props: { instance, state: { status: 'loading', result: null, error: null } } })
    expect(loading.text()).toContain('Running synthetic query')
    expect(loading.find('[data-testid="distribution-chart"]').exists()).toBe(false)

    const error = {
      status: 'error' as const,
      result: null,
      error: Object.assign(new Error('Query failed'), { code: 'WORKSPACE_STALE', requestId: 'r1', status: 409 }),
    }
    const failed = mount(DataTable, { props: { instance, state: error as never } })
    expect(failed.text()).toContain('The query failed')
    expect(failed.find('[data-testid="data-table"]').exists()).toBe(false)

    const base = queryResultFor({
      workspace_id: 'b'.repeat(32),
      revision: 1,
      spec_digest: 'sha256:' + 'c'.repeat(64),
      instance_id: 'counts',
      filters: {},
    })
    const noRows = { ...base, result: { ...base.result, rows: [] } }
    const empty = mount(DataTable, { props: { instance, state: { status: 'ready', result: noRows, error: null } } })
    expect(empty.get('[data-testid="no-observations"]').text()).toContain('No matching observations')
    expect(empty.get('[data-testid="sample-summary"]').text()).toContain('3 eligible')
  })
})
