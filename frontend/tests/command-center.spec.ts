import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import { apiKey } from '@/api/inject'
import { createAppRouter } from '@/router'
import { useConnectionStore } from '@/stores/connection'
import CommandCenterView from '@/views/CommandCenterView.vue'

import { envelope, fakeApi, syntheticRecord, syntheticSpec } from './support/fakeBackend'

function backend() {
  return fakeApi({
    'GET /api/v1/games': () =>
      envelope([
        { game_id: 'lol', name: 'League of Legends', priority: 'primary' },
        { game_id: 'valorant', name: 'VALORANT', priority: 'secondary' },
      ]),
    'GET /api/v1/datasets/status': () =>
      envelope([
        {
          game: 'lol',
          data_mode: 'synthetic',
          status: 'not_configured',
          reason: 'synthetic_dataset_not_implemented_in_m1',
          dataset_version: null,
          grid_mode: { status: 'disabled', reason: 'real_data_validation_gate_not_passed' },
          capability_coverage: { registered: 28, available: 0, unavailable: 28, unsupported: 0 },
          integrity_issue_categories: [],
        },
      ]),
    'GET /api/v1/predefined-tools': () =>
      envelope([
        {
          tool_id: 'synthetic-tool',
          title: 'Synthetic Explorer',
          description: 'Synthetic test workspace.',
          game: 'lol',
          validation_status: 'unavailable',
          spec: syntheticSpec,
        },
      ]),
    'GET /api/v1/workspaces': () => envelope({ items: [], next_cursor: null }),
    'GET /api/v1/metrics': () => envelope([]),
    'POST /api/v1/workspaces': () => envelope(syntheticRecord(), 201),
  })
}

async function mountView() {
  const { api, calls } = backend()
  const pinia = createPinia()
  const router = createAppRouter(createMemoryHistory())
  await router.push('/')
  const wrapper = mount(CommandCenterView, { global: { plugins: [pinia, router], provide: { [apiKey]: api } } })
  await flushPromises()
  return { wrapper, calls, router, pinia }
}

describe('Command Center', () => {
  it('shows API-reported data readiness without inventing statistics', async () => {
    const { wrapper } = await mountView()
    expect(wrapper.get('[data-testid="game-lol"]').attributes('aria-checked')).toBe('true')
    expect(wrapper.get('[data-testid="data-quality"]').text()).toContain('0 of 28 registered capabilities available')
    expect(wrapper.text()).toContain('No saved workspaces yet')
  })

  it('shows runtime AI status only as reported by the API', async () => {
    const { wrapper, pinia } = await mountView()
    expect(wrapper.find('[data-testid="runtime-ai-status"]').exists()).toBe(false)
    const connection = useConnectionStore(pinia)
    connection.system = {
      version: '0.1.0',
      data_mode: 'synthetic',
      synthetic_mode: { status: 'enabled', reason: 'default_development_mode' },
      metadata_mode: { status: 'disabled', reason: 'metadata_activation_gate_not_passed' },
      grid_mode: { status: 'disabled', reason: 'real_data_validation_gate_not_passed' },
      runtime_ai: { status: 'disabled', reason: 'runtime_ai_disabled_by_default' },
      registry_version: 'm1.1',
    }
    await flushPromises()
    expect(wrapper.get('[data-testid="runtime-ai-status"]').text()).toBe('Runtime AI: disabled')
  })


  it('uses metadata-mode wording when the API reports grid_metadata', async () => {
    const { wrapper, pinia } = await mountView()
    const connection = useConnectionStore(pinia)
    connection.system = {
      version: '0.1.0',
      data_mode: 'grid_metadata',
      synthetic_mode: { status: 'disabled', reason: 'metadata_mode_active' },
      metadata_mode: { status: 'enabled', reason: 'owner_attested_metadata_active' },
      grid_mode: { status: 'disabled', reason: 'real_data_validation_gate_not_passed' },
      runtime_ai: { status: 'disabled', reason: 'runtime_ai_disabled_by_default' },
      registry_version: 'm1.1',
    }
    await flushPromises()
    expect(wrapper.text()).toContain('owner-attested normalized export')
    expect(wrapper.text()).toContain('Metadata mode: owner-attested validated export')
    expect(wrapper.text()).not.toContain('independently authored synthetic data')
  })

  it('creates a workspace from a predefined tool through the API and opens it', async () => {
    const { wrapper, calls, router } = await mountView()
    const create = wrapper.get('[data-testid="create-workspace"]')
    expect(create.attributes('disabled')).toBeDefined()

    await wrapper.get('[data-testid="tool-select"]').setValue('synthetic-tool')
    await wrapper.get('[data-testid="title-input"]').setValue('  Opponent review  ')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    const post = calls.find((call) => call.method === 'POST')!
    const body = (await post.json()) as typeof syntheticSpec
    expect(body.workspace.title).toBe('Opponent review')
    expect(body.components).toEqual(syntheticSpec.components)
    expect(router.currentRoute.value.name).toBe('workspace')
    expect(router.currentRoute.value.params.id).toBe('a'.repeat(32))
  })
})
