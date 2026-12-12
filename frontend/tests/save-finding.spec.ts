import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import type { QueryRequest, ScenarioComparison, WorkspaceLink } from '@/api/client'
import { apiKey } from '@/api/inject'
import QueryStateView from '@/components/analytics/QueryStateView.vue'
import DataTable from '@/components/analytics/DataTable.vue'
import DistributionChart from '@/components/analytics/DistributionChart.vue'
import SaveFindingDialog from '@/components/findings/SaveFindingDialog.vue'
import DraftValidationSummary from '@/components/draft/DraftValidationSummary.vue'
import ScenarioComparisonView from '@/components/draft/ScenarioComparison.vue'
import { captureFromQueryResult } from '@/findings/findingCapture'
import { createAppRouter } from '@/router'
import { useDraftStore } from '@/stores/draft'
import WorkspaceView from '@/views/WorkspaceView.vue'

import {
  draftAssessmentFor,
  envelope,
  fearlessScenario,
  fearlessSpec,
  filterOptionsResponse,
  pickBanRecord,
  pickBanSpec,
  preparationBackend,
  preparationSessionFixture,
  queryResultFor,
} from './support/fakeBackend'

const instance = pickBanSpec.components[0]!

function readyState() {
  const result = queryResultFor({
    workspace_id: 'a'.repeat(32),
    revision: 3,
    spec_digest: 'sha256:' + 'c'.repeat(64),
    instance_id: 'counts',
    filters: { opponent: null, patch: null },
  })
  return { result, state: { status: 'ready' as const, result, error: null } }
}

function comparisonFixture(): ScenarioComparison {
  return {
    left: { scenario_id: 'baseline', name: 'Baseline', digest: 'sha256:' + 'a'.repeat(64) },
    right: { scenario_id: 'alternative', name: 'Alternative', digest: 'sha256:' + 'b'.repeat(64) },
    games: [],
    left_issue_count: 0,
    right_issue_count: 0,
    differing_games: 1,
    workspace_binding_verified: true,
    scenario_persisted: true,
    evidence_ref: 'ev_comparison_synthetic',
    evidence_classification: 'hypothetical_scenario',
  }
}

function linkFor(workspaceId: string): WorkspaceLink {
  return {
    link_id: 'l'.repeat(32),
    workspace_id: workspaceId,
    role: 'scouting',
    title: 'Synthetic Usage Workspace',
    revision: 2,
    spec_digest: 'sha256:' + 'c'.repeat(64),
    scenario_id: null,
    scenario_digest: null,
    stale: false,
    created_at: '2026-01-01T00:00:00.000000Z',
  }
}

async function mountDialog(
  fake: ReturnType<typeof preparationBackend>,
  capture: ReturnType<typeof captureFromQueryResult>,
  defaultSessionId?: string,
) {
  const router = createAppRouter(createMemoryHistory())
  await router.push('/')
  const wrapper = mount(SaveFindingDialog, {
    props: { capture, game: 'lol', defaultSessionId: defaultSessionId ?? null },
    global: { plugins: [createPinia(), router], provide: { [apiKey]: fake.api } },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, router }
}

describe('finding capture entry points', () => {
  it('captures an analytical query from the shared query state and forwards it from both renderers', async () => {
    const { result, state } = readyState()
    const queryView = mount(QueryStateView, { props: { instanceId: 'counts', state } })
    await queryView.get('[data-testid="save-finding-counts"]').trigger('click')
    expect(queryView.emitted('save-finding')?.[0]?.[0]).toMatchObject({
      evidenceRef: result.evidence_ref,
      workspaceId: 'a'.repeat(32),
      instanceId: 'counts',
      kind: 'analytical',
      origin: 'query',
      classification: 'verified_derived_calculation',
    })

    const table = mount(DataTable, { props: { instance, state } })
    await table.get('[data-testid="save-finding-counts"]').trigger('click')
    expect(table.emitted('save-finding')?.[0]?.[0]).toMatchObject({ evidenceRef: result.evidence_ref })

    const chart = mount(DistributionChart, { props: { instance, state } })
    await chart.get('[data-testid="save-finding-counts"]').trigger('click')
    expect(chart.emitted('save-finding')?.[0]?.[0]).toMatchObject({ evidenceRef: result.evidence_ref })
    queryView.unmount()
    table.unmount()
    chart.unmount()
  })

  it('captures a scenario comparison from its header action', async () => {
    const comparison = comparisonFixture()
    const wrapper = mount(ScenarioComparisonView, {
      props: {
        comparison,
        champions: [],
        workspaceId: 'w'.repeat(32),
        instanceId: 'draft-board',
      },
    })
    await wrapper.get('[data-testid="comparison-save-finding"]').trigger('click')
    expect(wrapper.emitted('save-finding')?.[0]?.[0]).toMatchObject({
      evidenceRef: 'ev_comparison_synthetic',
      workspaceId: 'w'.repeat(32),
      instanceId: 'draft-board',
      kind: 'scenario_comparison',
      origin: 'comparison',
      classification: 'hypothetical_scenario',
    })
    wrapper.unmount()
  })

  it('captures a draft rule assessment from the validation summary', async () => {
    const pinia = createPinia()
    const store = useDraftStore(pinia)
    store.assessment = draftAssessmentFor(fearlessScenario)
    const wrapper = mount(DraftValidationSummary, {
      props: {
        instance: fearlessSpec.components.find((item) => item.component_id === 'draft.validation-summary')!,
        workspaceId: 'd'.repeat(32),
      },
      global: { plugins: [pinia] },
    })
    await wrapper.get('[data-testid="draft-save-finding"]').trigger('click')
    expect(wrapper.emitted('save-finding')?.[0]?.[0]).toMatchObject({
      evidenceRef: 'ev_draft_assessment',
      workspaceId: 'd'.repeat(32),
      instanceId: 'draft-validation',
      kind: 'analytical',
      origin: 'rule_result',
      classification: 'hypothetical_scenario',
    })
    wrapper.unmount()
  })
})

describe('SaveFindingDialog', () => {
  it('saves the live evidence reference with the selected session revision and note', async () => {
    const { result } = readyState()
    const workspaceId = result.workspace_id
    const older = preparationSessionFixture({
      session_id: '1'.repeat(32),
      title: 'Older session',
      revision: 2,
      updated_at: '2026-01-01T00:00:00.000000Z',
      workspace_links: [linkFor(workspaceId)],
    })
    const newer = preparationSessionFixture({
      session_id: '2'.repeat(32),
      title: 'Newer session',
      revision: 7,
      updated_at: '2026-01-03T00:00:00.000000Z',
      workspace_links: [linkFor(workspaceId)],
    })
    const capture = captureFromQueryResult(result, 'counts')
    const fake = preparationBackend({
      sessions: [older, newer],
      evidence: {
        [result.evidence_ref]: {
          title: 'Observed pick and ban counts',
          classification: 'verified_derived_calculation',
          evidence: { metric_name: 'Observed pick and ban counts', workspace_id: workspaceId },
          result: { rows: [] },
        },
      },
    })
    const { wrapper } = await mountDialog(fake, capture, newer.session_id)
    const select = wrapper.get('[data-testid="save-finding-session"]')
    expect((select.element as HTMLSelectElement).value).toBe(newer.session_id)
    expect(wrapper.get('[data-testid="save-finding-classification"]').text()).toBe('Verified derived calculation')
    expect((wrapper.get('[data-testid="save-finding-title"]').element as HTMLInputElement).value).toBe(
      'Observed pick and ban counts',
    )

    await wrapper.get('[data-testid="save-finding-note"]').setValue('Relevant for game two.')
    await wrapper.get('[data-testid="save-finding-submit"]').trigger('click')
    await flushPromises()

    const post = fake.calls.find((call) => call.method === 'POST' && call.url.endsWith('/findings'))!
    const body = (await post.clone().json()) as Record<string, unknown>
    expect(body).toEqual({
      expected_revision: 7,
      evidence_ref: result.evidence_ref,
      workspace_id: workspaceId,
      instance_id: 'counts',
      note: 'Relevant for game two.',
    })
    expect(body).not.toHaveProperty('snapshot')
    expect(body).not.toHaveProperty('title')
    expect(wrapper.get('[data-testid="save-finding-success"]').text()).toContain('Newer session')
    expect(wrapper.get('[data-testid="save-finding-session-link"]').attributes('href')).toContain(
      `/prepare/${newer.session_id}`,
    )
    wrapper.unmount()
  })

  it('defaults to the most recent session for the matching game and links to /prepare when none exist', async () => {
    const { result } = readyState()
    const older = preparationSessionFixture({
      session_id: '3'.repeat(32),
      title: 'Older session',
      updated_at: '2026-01-01T00:00:00.000000Z',
    })
    const newer = preparationSessionFixture({
      session_id: '4'.repeat(32),
      title: 'Recent session',
      updated_at: '2026-01-04T00:00:00.000000Z',
    })
    const capture = captureFromQueryResult(result)
    const fake = preparationBackend({ sessions: [older, newer] })
    const { wrapper } = await mountDialog(fake, capture)
    expect((wrapper.get('[data-testid="save-finding-session"]').element as HTMLSelectElement).value).toBe(
      newer.session_id,
    )
    wrapper.unmount()

    const empty = preparationBackend({ sessions: [] })
    const emptyDialog = await mountDialog(empty, capture)
    expect(emptyDialog.wrapper.get('[data-testid="save-finding-empty"]').text()).toContain(
      'No preparation session for this game',
    )
    expect(emptyDialog.wrapper.get('[data-testid="save-finding-empty"] a').attributes('href')).toBe('/prepare')
    emptyDialog.wrapper.unmount()
  })
})

describe('WorkspaceView save-finding wiring', () => {
  it('opens the dialog for the workspace query and defaults to the ?preparation session', async () => {
    const record = pickBanRecord()
    const session = preparationSessionFixture({
      session_id: '5'.repeat(32),
      revision: 4,
      title: 'Workspace Preparation',
      workspace_links: [linkFor(record.id)],
    })
    const queryBodies = new Map<string, QueryRequest>()
    const fake = preparationBackend({
      sessions: [session],
      extraRoutes: {
        [`GET /api/v1/workspaces/${record.id}`]: () => envelope(record),
        'GET /api/v1/components': () =>
          envelope([
            { component_id: 'chart.distribution', name: 'Distribution chart' },
            { component_id: 'table.data', name: 'Data table' },
          ]),
        'GET /api/v1/filter-options': () => envelope(filterOptionsResponse),
        'POST /api/v1/queries': async (request) => {
          const body = (await request.json()) as QueryRequest
          queryBodies.set(body.instance_id, body)
          return envelope(queryResultFor(body))
        },
      },
    })
    const router = createAppRouter(createMemoryHistory())
    await router.push(`/workspaces/${record.id}?preparation=${session.session_id}`)
    const wrapper = mount(WorkspaceView, {
      props: { id: record.id },
      global: { plugins: [createPinia(), router], provide: { [apiKey]: fake.api } },
      attachTo: document.body,
    })
    await flushPromises()

    await wrapper.get('[data-testid="save-finding-counts"]').trigger('click')
    await flushPromises()
    expect((wrapper.get('[data-testid="save-finding-session"]').element as HTMLSelectElement).value).toBe(
      session.session_id,
    )
    await wrapper.get('[data-testid="save-finding-note"]').setValue('Saved from the workspace.')
    await wrapper.get('[data-testid="save-finding-submit"]').trigger('click')
    await flushPromises()

    const post = fake.calls.find((call) => call.method === 'POST' && call.url.endsWith('/findings'))!
    const body = (await post.clone().json()) as Record<string, unknown>
    const expectedResult = queryResultFor(queryBodies.get('counts')!)
    expect(body).toMatchObject({
      expected_revision: 4,
      evidence_ref: expectedResult.evidence_ref,
      workspace_id: record.id,
      instance_id: 'counts',
      note: 'Saved from the workspace.',
    })
    expect(body).not.toHaveProperty('snapshot')
    expect(wrapper.get('[data-testid="save-finding-success"]').text()).toContain('Workspace Preparation')
    wrapper.unmount()
  })
})
