import { mount, RouterLinkStub } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { defineComponent, h } from 'vue'

import { ApiError, type DatasetStatus } from '@/api/client'
import DataQualityIndicator from '@/components/DataQualityIndicator.vue'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import SidebarNavigation from '@/components/SidebarNavigation.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'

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
    expect(text).toContain('0 of 28 registered capabilities available')
    expect(text).toContain('Real GRID data: disabled')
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
    expect(text).toContain('Event-backed GRID: disabled')
    expect(text).toContain('metadata: owner_attested_metadata_active')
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
})
