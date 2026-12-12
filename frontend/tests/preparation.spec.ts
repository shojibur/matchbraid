import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import { apiKey } from '@/api/inject'
import { createAppRouter } from '@/router'
import PreparationCenterView from '@/views/PreparationCenterView.vue'
import PreparationSessionView from '@/views/PreparationSessionView.vue'

import {
  envelope,
  fearlessSpec,
  preparationBackend,
  preparationSessionFixture,
  savedFindingFixture,
  syntheticRecord,
} from './support/fakeBackend'

const gamesRoute = {
  'GET /api/v1/games': () =>
    envelope([
      { game_id: 'lol', name: 'League of Legends', priority: 'primary' },
      { game_id: 'valorant', name: 'VALORANT', priority: 'secondary' },
    ]),
}

function workspaceFor(id: string) {
  return syntheticRecord({
    id,
    revision: 2,
    content_digest: 'sha256:' + 'c'.repeat(64),
    spec: {
      ...fearlessSpec,
      workspace: { ...fearlessSpec.workspace, id, title: 'Synthetic Fearless Lab' },
    },
  })
}

async function mountCenter(fake: ReturnType<typeof preparationBackend>) {
  const router = createAppRouter(createMemoryHistory())
  await router.push('/prepare')
  const wrapper = mount(PreparationCenterView, {
    global: { plugins: [createPinia(), router], provide: { [apiKey]: fake.api } },
  })
  await flushPromises()
  return { wrapper, router }
}

async function mountSession(fake: ReturnType<typeof preparationBackend>, id: string) {
  const router = createAppRouter(createMemoryHistory())
  await router.push(`/prepare/${id}`)
  const wrapper = mount(PreparationSessionView, {
    props: { id },
    global: { plugins: [createPinia(), router], provide: { [apiKey]: fake.api } },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, router }
}

describe('Match Preparation Center', () => {
  it('creates a session with explicit context and reopens it from the list', async () => {
    const fake = preparationBackend({ sessions: [], extraRoutes: gamesRoute })
    const { wrapper, router } = await mountCenter(fake)
    expect(wrapper.text()).toContain('No preparation sessions yet')

    await wrapper.get('[data-testid="preparation-our-team"]').setValue('  North Star  ')
    await wrapper.get('[data-testid="preparation-opponent"]').setValue('  South Star  ')
    await wrapper.get('[data-testid="preparation-date"]').setValue('2026-03-05')
    await wrapper.get('[data-testid="preparation-best-of"]').setValue('5')
    await wrapper.get('[data-testid="preparation-title"]').setValue('  Playoff preparation  ')
    await wrapper.get('[data-testid="preparation-notes"]').setValue('Coach-authored context.')
    await wrapper.get('[data-testid="preparation-objectives"]').setValue('Review drafts\nConfirm fearless plan')
    expect((wrapper.get('[data-testid="preparation-historical-period"]').element as HTMLInputElement).value).toBe(
      'Unavailable',
    )
    await wrapper.get('[data-testid="preparation-create-form"]').trigger('submit')
    await flushPromises()

    const post = fake.calls.find((call) => call.method === 'POST')!
    expect(await post.clone().json()).toMatchObject({
      game: 'lol',
      our_team: 'North Star',
      opponent: 'South Star',
      planned_match_date: '2026-03-05',
      best_of: 5,
      title: 'Playoff preparation',
      coach_notes: 'Coach-authored context.',
      historical_period: 'Unavailable',
      tournament_context: 'Unavailable',
      objectives: ['Review drafts', 'Confirm fearless plan'],
    })
    const created = fake.sessions()[0]!
    expect(router.currentRoute.value.name).toBe('preparation')
    expect(router.currentRoute.value.params.id).toBe(created.session_id)
    wrapper.unmount()

    const reopened = await mountCenter(fake)
    expect(reopened.wrapper.get('[data-testid="preparation-list"]').text()).toContain('Playoff preparation')
    expect(reopened.wrapper.text()).toContain('North Star vs South Star')
    reopened.wrapper.unmount()
  })
})

describe('Match Preparation session', () => {
  it('edits context, links and unlinks workspaces, and reopens saved state', async () => {
    const id = '1'.repeat(32)
    const workspaceId = 'a'.repeat(32)
    const fake = preparationBackend({
      sessions: [preparationSessionFixture({ session_id: id, title: 'Original title' })],
      workspaces: [workspaceFor(workspaceId)],
      extraRoutes: gamesRoute,
    })
    const { wrapper } = await mountSession(fake, id)

    expect(wrapper.get('[data-testid="session-revision"]').text()).toContain('Revision 1')
    await wrapper.get('[data-testid="session-title"]').setValue('Updated preparation')
    await wrapper.get('[data-testid="session-state"]').setValue('ready')
    await wrapper.get('[data-testid="session-objectives"]').setValue('Objective one')
    await wrapper.get('[data-testid="session-edit-form"]').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[data-testid="preparation-saved"]').text()).toBe('Preparation saved as revision 2.')
    expect(fake.session(id)).toMatchObject({ title: 'Updated preparation', status: 'ready', objectives: ['Objective one'] })

    await wrapper.get('[data-testid="link-workspace-select"]').setValue(workspaceId)
    await wrapper.get('[data-testid="link-role-select"]').setValue('draft')
    await wrapper.get('[data-testid="link-scenario-input"]').setValue('baseline')
    await wrapper.get('[data-testid="link-workspace-form"]').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[data-testid="link-message"]').text()).toBe('Workspace linked at revision 3.')
    expect(wrapper.get('[data-testid="linked-workspaces"]').text()).toContain('Synthetic Fearless Lab')
    expect(wrapper.get('[data-testid="linked-workspaces"]').text()).toContain('scenario baseline')

    const link = fake.session(id)!.workspace_links[0]!
    await wrapper.get(`[data-testid="unlink-workspace-${link.link_id}"]`).trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-testid="link-message"]').text()).toBe('Workspace unlinked at revision 4.')
    expect(fake.session(id)!.workspace_links).toHaveLength(0)

    wrapper.unmount()
    const reopened = await mountSession(fake, id)
    expect((reopened.wrapper.get('[data-testid="session-title"]').element as HTMLInputElement).value).toBe(
      'Updated preparation',
    )
    expect(reopened.wrapper.get('[data-testid="session-status"]').text()).toBe('Ready')
    reopened.wrapper.unmount()
  })

  it('edits and deletes saved findings while keeping their snapshot visible', async () => {
    const id = '2'.repeat(32)
    const finding = savedFindingFixture({ finding_id: 'f'.repeat(32), note: 'Original note' })
    const fake = preparationBackend({
      sessions: [preparationSessionFixture({ session_id: id, findings: [finding] })],
      extraRoutes: gamesRoute,
    })
    const { wrapper } = await mountSession(fake, id)

    expect(wrapper.get(`[data-testid="finding-classification-${finding.finding_id}"]`).text()).toBe(
      'Verified derived calculation',
    )
    expect(wrapper.get(`[data-testid="finding-snapshot-${finding.finding_id}"]`).text()).toContain(
      'observed_game_count',
    )
    expect(wrapper.get('[data-testid="finding-workspace-gone"]').text()).toContain('no longer linked')

    await wrapper.get(`[data-testid="finding-note-${finding.finding_id}"]`).setValue('Updated note')
    await wrapper.get(`[data-testid="save-finding-note-${finding.finding_id}"]`).trigger('click')
    await flushPromises()
    expect(fake.session(id)!.findings[0]!.note).toBe('Updated note')

    vi.spyOn(window, 'confirm').mockReturnValue(true)
    await wrapper.get(`[data-testid="delete-finding-${finding.finding_id}"]`).trigger('click')
    await flushPromises()
    expect(fake.session(id)!.findings).toHaveLength(0)
    expect(wrapper.find(`[data-testid="finding-${finding.finding_id}"]`).exists()).toBe(false)
    wrapper.unmount()
  })

  it('shows a reload prompt on revision conflict', async () => {
    const id = '3'.repeat(32)
    const fake = preparationBackend({
      sessions: [preparationSessionFixture({ session_id: id, revision: 1, title: 'Local title' })],
      extraRoutes: gamesRoute,
    })
    const { wrapper } = await mountSession(fake, id)
    await fake.api.updatePreparation(id, { expected_revision: 1, title: 'External edit' })

    await wrapper.get('[data-testid="session-title"]').setValue('Stale edit')
    await wrapper.get('[data-testid="session-edit-form"]').trigger('submit')
    await flushPromises()

    const alert = wrapper.get('[role="alert"]')
    expect(alert.text()).toContain('This preparation changed since you opened it')
    expect(alert.text()).toContain('REVISION_CONFLICT')
    await alert.get('button').trigger('click')
    await flushPromises()
    expect((wrapper.get('[data-testid="session-title"]').element as HTMLInputElement).value).toBe('External edit')
    wrapper.unmount()
  })
})