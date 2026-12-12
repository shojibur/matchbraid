import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import { apiKey } from '@/api/inject'
import { createAppRouter } from '@/router'
import { useUiStore } from '@/stores/ui'
import StudioView from '@/views/StudioView.vue'

import { envelope, errorEnvelope, fakeApi, readyValidation, studioCandidateSpec, studioGenerationFor, studioRoutes, studioStatus } from './support/fakeBackend'

async function mountStudio(routes = studioRoutes()) {
  const backend = fakeApi(routes)
  const router = createAppRouter(createMemoryHistory())
  await router.push('/studio')
  await router.isReady()
  const wrapper = mount(StudioView, {
    global: { plugins: [createPinia(), router], provide: { [apiKey]: backend.api } },
  })
  await flushPromises()
  return { wrapper, backend, router }
}

describe('Braid Studio', () => {
  it('generates a validated candidate and saves it through the normal workspace flow', async () => {
    const { wrapper, backend } = await mountStudio()
    expect(wrapper.get('[data-testid="studio-status"]').text()).toContain('deterministic-test')
    await wrapper.get('[data-testid="studio-request"]').setValue('Create a champion usage workspace with chart, table and filters')
    await wrapper.get('[data-testid="studio-generate"]').trigger('click')
    await flushPromises()

    expect(wrapper.get('[data-testid="studio-validation"]').text()).toContain('Candidate: ready')
    expect((wrapper.get('[data-testid="studio-spec-editor"]').element as HTMLTextAreaElement).value).toContain('Studio Champion Usage')
    await wrapper.get('[data-testid="studio-save"]').trigger('click')
    await flushPromises()

    const create = backend.calls.find((request) => request.method === 'POST' && new URL(request.url).pathname === '/api/v1/workspaces')
    expect(create).toBeTruthy()
    const body = (await create!.json()) as { workspace: { origin: { kind: string } } }
    expect(body.workspace.origin.kind).toBe('ai_generated')
  })

  it('revises the current candidate with a follow-up instruction', async () => {
    const { wrapper } = await mountStudio()
    await wrapper.get('[data-testid="studio-request"]').setValue('Create a champion usage workspace')
    await wrapper.get('[data-testid="studio-generate"]').trigger('click')
    await flushPromises()

    await wrapper.get('[data-testid="studio-request"]').setValue('Revise the table to ascending order')
    await wrapper.get('[data-testid="studio-generate"]').trigger('click')
    await flushPromises()

    const editor = (wrapper.get('[data-testid="studio-spec-editor"]').element as HTMLTextAreaElement).value
    expect(editor).toContain('count_asc')
    expect(editor).toContain('Studio Champion Usage')
  })

  it('reports unsupported requests without creating a substitute', async () => {
    const { wrapper } = await mountStudio()
    await wrapper.get('[data-testid="studio-request"]').setValue('Show historical bans and draft order')
    await wrapper.get('[data-testid="studio-generate"]').trigger('click')
    await flushPromises()

    expect(wrapper.get('[data-testid="studio-unsupported"]').text()).toContain('historical_bans_unavailable')
    expect(wrapper.find('[data-testid="studio-save"]').exists()).toBe(false)
  })

  it('validates edited specifications before save', async () => {
    const { wrapper } = await mountStudio()
    await wrapper.get('[data-testid="studio-request"]').setValue('Create a champion usage workspace')
    await wrapper.get('[data-testid="studio-generate"]').trigger('click')
    await flushPromises()

    const edited = JSON.parse(JSON.stringify(studioCandidateSpec)) as Record<string, unknown>
    edited.workspace = { ...(edited.workspace as Record<string, unknown>), title: 'Edited Studio Workspace' }
    await wrapper.get('[data-testid="studio-spec-editor"]').setValue(JSON.stringify(edited, null, 2))
    await wrapper.get('[data-testid="studio-apply-edits"]').trigger('click')
    await flushPromises()

    expect(wrapper.get('[data-testid="studio-validation"]').text()).toContain('Edits validated')
    expect((wrapper.get('[data-testid="studio-spec-editor"]').element as HTMLTextAreaElement).value).toContain('Edited Studio Workspace')
    expect(readyValidation().status).toBe('ready')
  })

  it('discards a response that arrives after the selected game changes', async () => {
    let resolveResponse: ((response: Response) => void) | null = null
    const routes = {
      ...studioRoutes(),
      'POST /api/v1/studio/generate': () =>
        new Promise<Response>((resolve) => {
          resolveResponse = resolve
        }),
    }
    const { wrapper } = await mountStudio(routes)
    const ui = useUiStore()
    await wrapper.get('[data-testid="studio-request"]').setValue('Create a champion usage workspace')
    await wrapper.get('[data-testid="studio-generate"]').trigger('click')
    ui.selectGame('valorant')
    await flushPromises()

    resolveResponse!(envelope(studioGenerationFor('Create a champion usage workspace')))
    await flushPromises()

    expect(wrapper.find('[data-testid="studio-validation"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="studio-save"]').exists()).toBe(false)
  })

  it('keeps the non-AI path visible and disables generation when AI is off', async () => {
    const routes = {
      ...studioRoutes(),
      'GET /api/v1/studio/status': () => envelope({ ...studioStatus, enabled: false, provider: 'disabled', model: null }),
    }
    const { wrapper } = await mountStudio(routes)
    expect(wrapper.get('[data-testid="studio-disabled"]').text()).toContain('Runtime AI is disabled')
    expect(wrapper.get('[data-testid="studio-generate"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-testid="studio-request"]').exists()).toBe(true)
  })

  it('surfaces provider failures without losing the candidate', async () => {
    const routes = {
      ...studioRoutes(),
      'POST /api/v1/studio/generate': async () => errorEnvelope('STUDIO_PROVIDER_TIMEOUT', 'The AI provider did not respond within the configured timeout.', 503),
    }
    const { wrapper } = await mountStudio(routes)
    await wrapper.get('[data-testid="studio-request"]').setValue('Create a champion usage workspace')
    await wrapper.get('[data-testid="studio-generate"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-testid="studio-request"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('Studio request failed')
    expect(wrapper.text()).toContain('did not respond')
    expect(studioGenerationFor('x').status).toBe('candidate')
  })
})