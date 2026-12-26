import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import type { DraftCommand, DraftScenario, ScenarioPool, WorkspaceRecord } from '@/api/client'
import { apiKey } from '@/api/inject'
import { createAppRouter } from '@/router'
import { useDraftStore } from '@/stores/draft'
import WorkspaceView from '@/views/WorkspaceView.vue'

import {
  applyFake,
  assessFake,
  draftBackend,
  draftCatalog,
  draftProfile,
  envelope,
  fakeApi,
  fearlessScenario,
  fearlessSpec,
  readyValidation,
} from './support/fakeBackend'

const champion = (number: number) => `synthetic-fearless-${String(number).padStart(2, '0')}`

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

/** Minimal deterministic stand-in for the backend draft endpoints; the real rules stay server-side. */
function setup(initial: DraftScenario = fearlessScenario) {
  const backend = draftBackend(initial)
  const store = useDraftStore()
  const spec = { ...fearlessSpec, scenarios: [clone(initial)] }
  store.initialize(spec, spec.components[0]!.parameters, {
    workspace_id: 'd'.repeat(32),
    revision: 1,
    spec_digest: 'sha256:' + 'c'.repeat(64),
    instance_id: 'draft-board',
  })
  return { ...backend, store }
}

async function load(store: ReturnType<typeof useDraftStore>, api: ReturnType<typeof draftBackend>['api']) {
  await store.loadReferenceData(api)
  await store.assess(api)
}

function addSelection(store: ReturnType<typeof useDraftStore>, api: ReturnType<typeof draftBackend>['api'], gameId: string, teamId: string, action: 'pick' | 'ban', championId: string, role: 'top' | 'jungle' | 'middle' | 'bottom' | 'support' | null = null) {
  return store.apply(api, {
    type: 'add_selection',
    game_id: gameId,
    team_id: teamId,
    action,
    champion_id: championId,
    role,
  })
}

describe('draft scenario store', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('sets up a best-of series from the draft component parameters', () => {
    const store = useDraftStore()
    const parameters = { ...fearlessSpec.components[0]!.parameters, best_of: 5 }
    store.initialize({ ...fearlessSpec, scenarios: [] }, parameters)
    expect(store.scenario).toMatchObject({
      rules_profile_id: 'lol-fst-2025-fearless-v1',
      champion_catalog_version: 'synthetic-fearless-champions-v1',
      best_of: 5,
    })
    expect(store.scenario!.games.map((game) => game.game_number)).toEqual([1, 2, 3, 4, 5])
    expect(store.scenario!.games.every((game) => game.status === 'hypothetical')).toBe(true)
    expect(store.dirty).toBe(false)
  })

  it('adds and removes picks and standard bans through the backend', async () => {
    const { store, api } = setup()
    await load(store, api)
    expect(store.status).toBe('ready')
    expect(store.dirty).toBe(false)

    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(1), 'top')
    expect(store.scenario!.games[0]!.selections!).toHaveLength(1)
    expect(store.scenario!.games[0]!.selections![0]!).toMatchObject({ action: 'pick', role: 'top' })
    expect(store.dirty).toBe(true)

    await addSelection(store, api, 'game-1', 'coach-team-b', 'ban', champion(2))
    expect(store.scenario!.games[0]!.selections!).toHaveLength(2)
    expect(store.scenario!.games[0]!.selections![1]!).toMatchObject({ action: 'ban', role: null })

    const selectionId = store.scenario!.games[0]!.selections![0]!.selection_id
    await store.apply(api, { type: 'remove_selection', game_id: 'game-1', selection_id: selectionId })
    expect(store.scenario!.games[0]!.selections!.map((item) => item.action)).toEqual(['ban'])
  })

  it('projects Fearless locks from earlier hypothetical games and rejects illegal commands without changing state', async () => {
    const { store, api } = setup()
    await load(store, api)
    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(1), 'top')

    const game2 = store.assessment!.games.find((game) => game.game_id === 'game-2')!
    expect(game2.projected_fearless_champion_ids).toContain(champion(1))
    expect(game2.confirmed_fearless_champion_ids).toEqual([])

    await addSelection(store, api, 'game-2', 'coach-team-b', 'pick', champion(1), 'middle')
    expect(store.commandIssues[0]).toMatchObject({ code: 'projected_fearless_champion_unavailable', projected: true })
    expect(store.scenario!.games[1]!.selections!).toHaveLength(0)
  })

  it('undoes the latest successful command and resets the plan', async () => {
    const { store, api } = setup()
    await load(store, api)
    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(1), 'top')
    await addSelection(store, api, 'game-1', 'coach-team-a', 'ban', champion(2))
    expect(store.scenario!.games[0]!.selections!).toHaveLength(2)

    await store.undo(api)
    expect(store.scenario!.games[0]!.selections!.map((item) => item.action)).toEqual(['pick'])
    await store.undo(api)
    expect(store.scenario!.games[0]!.selections!).toEqual([])
    expect(store.canUndo).toBe(false)

    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(3), 'jungle')
    await store.reset(api)
    expect(store.scenario!.games.every((game) => game.selections!.length === 0 && game.status === 'hypothetical')).toBe(true)
  })

  it('locks completed games until the latest completed game is reopened', async () => {
    const { store, api } = setup()
    await load(store, api)
    let number = 1
    for (const teamId of ['coach-team-a', 'coach-team-b']) {
      for (let index = 0; index < 5; index += 1) {
        await addSelection(store, api, 'game-1', teamId, 'pick', champion(number), 'top')
        number += 1
      }
      for (let index = 0; index < 5; index += 1) {
        await addSelection(store, api, 'game-1', teamId, 'ban', champion(number))
        number += 1
      }
    }
    await store.apply(api, { type: 'mark_completed', game_id: 'game-1' })
    expect(store.commandIssues).toEqual([])
    expect(store.scenario!.games[0]!.status).toBe('completed')
    expect(store.assessment!.valid).toBe(true)
    expect(store.assessment!.games[1]!.confirmed_fearless_champion_ids).toContain(champion(1))

    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(30), 'jungle')
    expect(store.commandIssues[0]?.code).toBe('completed_game_locked')
    expect(store.scenario!.games[0]!.selections).toHaveLength(20)

    await store.apply(api, { type: 'reopen_latest_completed' })
    expect(store.scenario!.games[0]!.status).toBe('hypothetical')
    expect(store.assessment!.games[1]!.projected_fearless_champion_ids).toContain(champion(1))
  })

  it('tracks coach-authored pools and depleted remaining options', async () => {
    const { store, api } = setup()
    await load(store, api)
    const pools: ScenarioPool[] = [
      { team_id: 'coach-team-a', role: 'top', champion_ids: [champion(1)], source: 'coach_authored' },
    ]
    await store.setPools(api, pools)
    expect(store.scenario!.pools).toEqual(pools)

    let pool = store.assessment!.games[0]!.pools[0]!
    expect(pool).toMatchObject({ team_id: 'coach-team-a', role: 'top', depleted: false, source: 'coach_authored' })
    expect(pool.remaining_champion_ids).toEqual([champion(1)])

    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(1), 'top')
    pool = store.assessment!.games[0]!.pools[0]!
    expect(pool.remaining_champion_ids).toEqual([])
    expect(pool.depleted).toBe(true)
    expect(store.assessment!.games[1]!.pools[0]!.depleted).toBe(true)
  })

  it('syncs the series format into component parameters on save', async () => {
    const initial = clone(fearlessScenario)
    const { store, api } = setup(initial)
    await load(store, api)
    await store.configureBestOf(api, 5)
    expect(store.scenario!.best_of).toBe(5)

    const record: WorkspaceRecord = {
      id: 'd'.repeat(32),
      revision: 1,
      schema_version: 1,
      data_mode: 'synthetic',
      content_digest: 'sha256:' + 'c'.repeat(64),
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      spec: { ...fearlessSpec, scenarios: [initial] },
      validation: readyValidation(fearlessSpec),
    }
    const backend = fakeApi({
      'PUT /api/v1/workspaces/dddddddddddddddddddddddddddddddd': async (request) => {
        const spec = (await request.json()) as WorkspaceRecord['spec']
        return envelope({ ...record, revision: 2, content_digest: 'sha256:' + 'e'.repeat(64), spec })
      },
    })
    const updated = await store.save(backend.api, record)
    const savedSpec = updated.spec
    expect(savedSpec.scenarios?.[0]?.best_of).toBe(5)
    expect(savedSpec.components[0]?.parameters.best_of).toBe(5)
  })

  it('duplicates independent branches, renames them, and compares deterministic differences', async () => {
    const { store, api } = setup()
    await load(store, api)
    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(1), 'top')

    await store.duplicateScenario(api)
    const alternativeId = store.activeScenarioId!
    expect(store.scenarios).toHaveLength(2)
    expect(store.scenario!.name).toBe('Baseline alternative')
    await addSelection(store, api, 'game-1', 'coach-team-b', 'pick', champion(2), 'jungle')
    expect(store.scenario!.games[0]!.selections!).toHaveLength(2)
    const copiedSelection = store.scenario!.games[0]!.selections![0]!.selection_id
    await store.apply(api, {
      type: 'remove_selection',
      game_id: 'game-1',
      selection_id: copiedSelection,
    })
    store.renameScenario(alternativeId, 'Aggressive alternative')

    expect(store.scenario!.name).toBe('Aggressive alternative')
    expect(store.scenario!.games[0]!.selections!).toHaveLength(1)
    const baseline = store.scenarios.find((item) => item.scenario_id === 'baseline')!
    expect(baseline.games[0]!.selections!).toHaveLength(1)
    expect(baseline.games[0]!.selections![0]!.champion_id).toBe(champion(1))

    await store.compareScenarios(api, 'baseline', alternativeId)
    expect(store.comparison).not.toBeNull()
    expect(store.comparison!.left.name).toBe('Baseline')
    expect(store.comparison!.right.name).toBe('Aggressive alternative')
    expect(store.comparison!.games[0]!.projected_locks_only_left).toContain(champion(1))
    expect(store.comparison!.games[0]!.projected_locks_only_right).toContain(champion(2))

    await store.setActiveScenario(api, 'baseline')
    expect(store.scenario!.games[0]!.selections![0]!.champion_id).toBe(champion(1))
    expect(store.scenarios.find((item) => item.scenario_id === alternativeId)!.games[0]!.selections![0]!.champion_id).toBe(champion(2))
  })

  it('saves scenarios through the revisioned workspace update and restores state on reopen', async () => {
    const initial = clone(fearlessScenario)
    const { store, api } = setup(initial)
    await load(store, api)
    await addSelection(store, api, 'game-1', 'coach-team-a', 'pick', champion(1), 'top')

    const record: WorkspaceRecord = {
      id: 'd'.repeat(32),
      revision: 2,
      schema_version: 1,
      data_mode: 'synthetic',
      content_digest: 'sha256:' + 'c'.repeat(64),
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      spec: { ...fearlessSpec, scenarios: [initial] },
      validation: readyValidation(fearlessSpec),
    }
    const backend = fakeApi({
      'PUT /api/v1/workspaces/dddddddddddddddddddddddddddddddd': async (request) => {
        const spec = (await request.json()) as WorkspaceRecord['spec']
        return envelope({ ...record, revision: 3, content_digest: 'sha256:' + 'e'.repeat(64), spec })
      },
    })
    const updated = await store.save(backend.api, record)
    expect(updated.revision).toBe(3)
    expect(store.dirty).toBe(false)

    const savedSpec = (await backend.calls[0]!.clone().json()) as WorkspaceRecord['spec']
    expect(savedSpec.scenarios?.[0]?.games[0]?.selections?.[0]?.champion_id).toBe(champion(1))

    store.initialize(updated.spec, fearlessSpec.components[0]!.parameters, {
      workspace_id: updated.id,
      revision: updated.revision,
      spec_digest: updated.content_digest,
      instance_id: 'draft-board',
    })
    await store.assess(api)
    expect(store.scenario!.games[0]!.selections![0]!.champion_id).toBe(champion(1))
    expect(store.dirty).toBe(false)
  })
})

describe('Fearless workspace UI', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('adds selections through the board, saves, and reopens them from the workspace', async () => {
    const record: WorkspaceRecord = {
      id: 'f'.repeat(32),
      revision: 1,
      schema_version: 1,
      data_mode: 'synthetic',
      content_digest: 'sha256:' + 'c'.repeat(64),
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      spec: { ...fearlessSpec, workspace: { ...fearlessSpec.workspace, id: 'f'.repeat(32) } },
      validation: readyValidation(fearlessSpec),
    }
    let saved = record
    const fake = fakeApi({
      [`GET /api/v1/workspaces/${record.id}`]: () => envelope(saved),
      'GET /api/v1/components': () =>
        envelope([
          { component_id: 'draft.selection-board', name: 'Draft selection board' },
          { component_id: 'draft.validation-summary', name: 'Draft validation summary' },
        ]),
      'GET /api/v1/filter-options': () => envelope([]),
      'GET /api/v1/draft-rules/profile': () => envelope(draftProfile),
      'GET /api/v1/draft-rules/catalog': () => envelope(draftCatalog),
      'POST /api/v1/draft-rules/assess': async (request) => {
        const body = (await request.json()) as { scenario: DraftScenario }
        return envelope(assessFake(body.scenario))
      },
      'POST /api/v1/draft-rules/apply': async (request) => {
        const body = (await request.json()) as { scenario: DraftScenario; command: DraftCommand }
        return envelope(applyFake(body.scenario, body.command))
      },
      [`PUT /api/v1/workspaces/${record.id}`]: async (request) => {
        const spec = (await request.json()) as WorkspaceRecord['spec']
        saved = { ...saved, revision: saved.revision + 1, content_digest: 'sha256:' + 'e'.repeat(64), spec }
        return envelope(saved)
      },
    })

    async function open() {
      const router = createAppRouter(createMemoryHistory())
      await router.push(`/workspaces/${record.id}`)
      const wrapper = mount(WorkspaceView, {
        props: { id: record.id },
        global: { plugins: [createPinia(), router], provide: { [apiKey]: fake.api } },
        attachTo: document.body,
      })
      await flushPromises()
      return wrapper
    }

    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})
    try {
      const wrapper = await open()
      expect(wrapper.find('[data-testid="draft-board"]').exists()).toBe(true)

      const searchInput = wrapper.get('[data-testid="draft-champion-search"]')
      expect(searchInput.element.tagName).toBe('INPUT')
      await searchInput.setValue('Aster')
      const filteredButtons = wrapper.findAll('[data-testid="draft-champion-grid"] button')
      expect(filteredButtons).toHaveLength(1)
      expect(filteredButtons[0]!.text()).toContain('Aster (synthetic)')
      await searchInput.setValue('')

      await wrapper.get('[data-testid="draft-add-champion"]').setValue(champion(1))
      await wrapper.get('[data-testid="draft-add-selection"]').trigger('click')
      await flushPromises()
      expect(wrapper.get('[data-testid="draft-picks-coach-team-a"]').text()).toContain('Aster (synthetic)')

      await wrapper.get('[data-testid="save-scenario"]').trigger('click')
      await flushPromises()
      expect(wrapper.get('[data-testid="scenario-saved"]').text()).toBe('Scenario saved as revision 2.')
      expect(saved.spec.scenarios?.[0]?.games[0]?.selections?.[0]?.champion_id).toBe(champion(1))

      wrapper.unmount()
      const reopened = await open()
      expect(reopened.get('[data-testid="draft-picks-coach-team-a"]').text()).toContain('Aster (synthetic)')
      expect(reopened.get('[data-testid="draft-game-status"]').text()).toContain('Hypothetical')
      reopened.unmount()

      expect(warnSpy).not.toHaveBeenCalled()
    } finally {
      warnSpy.mockRestore()
    }
  })
})
