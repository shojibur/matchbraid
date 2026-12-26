import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { defineComponent, h } from 'vue'
import { createMemoryHistory } from 'vue-router'

import { ApiError, type DatasetStatus, type Drill } from '@/api/client'
import { apiKey } from '@/api/inject'
import DataQualityIndicator from '@/components/DataQualityIndicator.vue'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import SidebarNavigation from '@/components/SidebarNavigation.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'
import { createAppRouter } from '@/router'
import DrillsView from '@/views/DrillsView.vue'
import PlaybookView from '@/views/PlaybookView.vue'

import { envelope, fakeApi } from './support/fakeBackend'

const Icon = defineComponent({ setup: () => () => h('svg') })

describe('shared foundation components', () => {
  it('StatusIndicator always pairs an icon with a text label', () => {
    const wrapper = mount(StatusIndicator, { props: { tone: 'error', label: 'Invalid configuration' } })
    expect(wrapper.text()).toBe('Invalid configuration')
    expect(wrapper.find('svg').exists()).toBe(true)
    expect(wrapper.attributes('data-tone')).toBe('error')
  })

  it('DataQualityIndicator reports coverage counts and never a fabricated analytical value', () => {
    const dataset: DatasetStatus = {
      game: 'lol',
      data_mode: 'synthetic',
      status: 'not_configured',
      reason: 'synthetic_dataset_not_implemented_in_m1',
      dataset_version: null,
      metadata_mode: { status: 'disabled', reason: 'metadata_activation_gate_not_passed' },
      grid_mode: { status: 'disabled', reason: 'real_data_validation_gate_not_passed' },
      capability_coverage: { registered: 28, available: 0, unavailable: 28, unsupported: 0 },
      integrity_issue_categories: [],
    }
    const text = mount(DataQualityIndicator, { props: { dataset } }).text()
    expect(text).toContain('No dataset configured')
    expect(text).toContain('0 of 28 analyses available')
    expect(text).toContain('Real match feed: not connected')
  })


  it('DataQualityIndicator distinguishes validated metadata from event-backed GRID mode', () => {
    const dataset: DatasetStatus = {
      game: 'lol',
      data_mode: 'grid_metadata',
      status: 'partial',
      reason: 'owner_attested_metadata_partial_game_coverage',
      dataset_version: 'grid-metadata-usage-test',
      metadata_mode: { status: 'enabled', reason: 'owner_attested_metadata_active' },
      grid_mode: { status: 'disabled', reason: 'real_data_validation_gate_not_passed' },
      capability_coverage: { registered: 28, available: 2, unavailable: 26, unsupported: 0 },
      integrity_issue_categories: ['metadata_session_invalid'],
    }
    const text = mount(DataQualityIndicator, { props: { dataset } }).text()
    expect(text).toContain('Real match feed: not connected')
    expect(text).toContain('Owner-attested metadata only')
    expect(text).not.toContain('Real GRID data: disabled')
  })

  it('SidebarNavigation links implemented routes and marks planned ones as non-interactive', () => {
    const wrapper = mount(SidebarNavigation, {
      props: { items: [{ label: 'Home', icon: Icon, to: '/' }, { label: 'Templates', icon: Icon }] },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    const links = wrapper.findAllComponents(RouterLinkStub)
    expect(links).toHaveLength(1)
    expect(links[0]!.props('to')).toBe('/')
    const planned = wrapper.get('[aria-disabled="true"]')
    expect(planned.text()).toContain('Templates')
    expect(planned.text()).toContain('Planned')
  })

  it('state components expose accessible roles and request references', async () => {
    expect(mount(LoadingState, { props: { label: 'Loading' } }).attributes('role')).toBe('status')
    expect(mount(EmptyState, { props: { title: 'Nothing yet' } }).text()).toContain('Nothing yet')
    let retried = false
    const error = new ApiError({ status: 503, code: 'SERVICE_NOT_READY', message: 'Not ready', requestId: 'req-123' })
    const wrapper = mount(ErrorState, { props: { title: 'Failed', error, retry: () => (retried = true) } })
    expect(wrapper.attributes('role')).toBe('alert')
    expect(wrapper.text()).toContain('SERVICE_NOT_READY')
    expect(wrapper.text()).toContain('req-123')
    await wrapper.get('button').trigger('click')
    expect(retried).toBe(true)
  })

  it('DrillsView and PlaybookView resolve and render EmptyState without Vue warnings', async () => {
    const drill: Drill = {
      drill_id: 'drill-1',
      title: 'Baron setup check',
      game: 'lol',
      data_mode: 'synthetic',
      revision: 1,
      source_type: 'manual',
      source_id: 'manual-1',
      source_kind: 'coach_authored',
      source_label: 'Coach-authored sequence',
      source_version: 'v1',
      decision_index: 1,
      visible_context: 'Mid wave pushed',
      decision_point: 'Contest or trade?',
      question: 'What is the call?',
      visible_events: [{ sequence: 1, label: 'Mid wave crashes', kind: 'coach_authored', team_id: null, source_ref: null }],
      responses: [{ response_id: 'response-1', label: 'Option A', text: 'Set vision' }],
      coach_feedback: '',
      discussion_notes: '',
      reveal_available: false,
      attempts: [],
      workspace_links: [],
      preparation_ids: [],
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    }
    const fake = fakeApi({
      'GET /api/v1/drills': () =>
        envelope({
          items: [
            {
              drill_id: drill.drill_id,
              title: drill.title,
              game: drill.game,
              data_mode: drill.data_mode,
              revision: drill.revision,
              source_type: drill.source_type,
              source_kind: drill.source_kind,
              attempt_count: 0,
              updated_at: drill.updated_at,
            },
          ],
          total: 1,
        }),
      'GET /api/v1/drills/drill-1': () => envelope(drill),
      'GET /api/v1/drills/sources': () => envelope([]),
      'GET /api/v1/workspaces': () => envelope({ items: [], total: 0 }),
      'GET /api/v1/match-preparations': () => envelope({ items: [], total: 0 }),
      'GET /api/v1/playbook': () => envelope({ items: [], total: 0 }),
    })

    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})
    try {
      const drillsRouter = createAppRouter(createMemoryHistory())
      await drillsRouter.push('/drills')
      const drillsWrapper = mount(DrillsView, {
        global: { plugins: [createPinia(), drillsRouter], provide: { [apiKey]: fake.api } },
      })
      await flushPromises()
      expect(drillsWrapper.findComponent(EmptyState).exists()).toBe(true)
      expect(drillsWrapper.text()).toContain('No response recorded yet')
      drillsWrapper.unmount()

      const playbookRouter = createAppRouter(createMemoryHistory())
      await playbookRouter.push('/playbook')
      const playbookWrapper = mount(PlaybookView, {
        global: { plugins: [createPinia(), playbookRouter], provide: { [apiKey]: fake.api } },
      })
      await flushPromises()
      expect(playbookWrapper.findComponent(EmptyState).exists()).toBe(true)
      expect(playbookWrapper.text()).toContain('No strategies yet')
      playbookWrapper.unmount()

      expect(warnSpy).not.toHaveBeenCalled()
    } finally {
      warnSpy.mockRestore()
    }
  })
})
