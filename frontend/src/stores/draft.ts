import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import {
  type Api,
  ApiError,
  type CatalogChampion,
  type ComponentInstance,
  type DraftAssessment,
  type DraftBinding,
  type DraftCommand,
  type DraftScenario,
  type GameAvailability,
  type RuleIssue,
  type RulesProfile,
  type ScenarioComparison,
  type ScenarioGame,
  type ScenarioPool,
  type WorkspaceRecord,
  type WorkspaceSpec,
} from '@/api/client'

type DraftParameters = ComponentInstance['parameters']
type UndoEntry = { scenarioId: string; scenario: DraftScenario }

const PROFILE_ID = 'lol-fst-2025-fearless-v1'
const CATALOG_VERSION = 'synthetic-fearless-champions-v1'
const DEFAULT_TEAMS = ['coach-team-a', 'coach-team-b']

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

function asApiError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function bestOf(value: unknown): 1 | 3 | 5 | null {
  return value === 1 || value === 3 || value === 5 ? value : null
}

function parameterString(parameters: DraftParameters | undefined, key: string, fallback: string): string {
  const value = parameters?.[key]
  return typeof value === 'string' && value.length > 0 ? value : fallback
}

/** A scenario shell derived from the draft component's declarative parameters (no rules here). */
export function scenarioFromParameters(parameters: DraftParameters | undefined): DraftScenario | null {
  const format = bestOf(parameters?.best_of)
  if (!format) return null
  const teamIds = [...DEFAULT_TEAMS]
  return {
    scenario_id: 'baseline',
    name: 'Baseline',
    rules_profile_id: parameterString(parameters, 'rules_profile_id', PROFILE_ID),
    champion_catalog_version: parameterString(parameters, 'champion_catalog_version', CATALOG_VERSION),
    best_of: format,
    team_ids: teamIds,
    games: Array.from({ length: format }, (_, index) => ({
      game_id: `game-${index + 1}`,
      game_number: index + 1,
      status: 'hypothetical',
      blue_team_id: teamIds[0]!,
      red_team_id: teamIds[1]!,
      selections: [],
    })),
    pools: [],
  }
}

/**
 * Transient coach-authored scenario state. The backend remains the rule authority: every mutation is
 * sent to `/draft-rules/apply`, and every assessment/availability is read from its response. The
 * workspace is only updated by an explicit save, which writes `spec.scenarios` through the normal
 * revisioned workspace endpoint.
 */
export const useDraftStore = defineStore('draft', () => {
  const scenarios = ref<DraftScenario[]>([])
  const activeScenarioId = ref<string | null>(null)
  const assessment = ref<DraftAssessment | null>(null)
  const comparison = ref<ScenarioComparison | null>(null)
  const comparing = ref(false)
  const comparisonError = ref<ApiError | null>(null)
  const profile = ref<RulesProfile | null>(null)
  const catalog = ref<CatalogChampion[]>([])
  const catalogVersion = ref<string | null>(null)
  const commandIssues = ref<RuleIssue[]>([])
  const status = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const busy = ref(false)
  const error = ref<ApiError | null>(null)
  const binding = ref<DraftBinding | null>(null)
  const undoStack = ref<UndoEntry[]>([])
  const savedSnapshot = ref('[]')

  let assessmentTicket = 0
  let commandTicket = 0

  const scenario = computed<DraftScenario | null>(
    () => scenarios.value.find((item) => item.scenario_id === activeScenarioId.value) ?? null,
  )
  const hasScenario = computed(() => scenario.value !== null)
  const dirty = computed(() => JSON.stringify(scenarios.value) !== savedSnapshot.value)
  const canUndo = computed(() => undoStack.value.length > 0)
  const availability = computed<Map<string, GameAvailability>>(
    () => new Map((assessment.value?.games ?? []).map((game) => [game.game_id, game])),
  )

  function replaceActive(next: DraftScenario): void {
    scenarios.value = scenarios.value.map((item) => (item.scenario_id === activeScenarioId.value ? next : item))
    if (!scenarios.value.some((item) => item.scenario_id === next.scenario_id)) {
      scenarios.value = [...scenarios.value, next]
      activeScenarioId.value = next.scenario_id
    }
  }

  function initialize(
    spec: WorkspaceSpec,
    parameters?: DraftParameters,
    nextBinding?: DraftBinding | null,
  ): void {
    const loaded = (spec.scenarios ?? []).map((item) => clone(item))
    scenarios.value = loaded.length > 0 ? loaded : []
    if (scenarios.value.length === 0) {
      const created = scenarioFromParameters(parameters)
      if (created) scenarios.value = [created]
    }
    const format = bestOf(parameters?.best_of)
    const profileId = parameterString(parameters, 'rules_profile_id', PROFILE_ID)
    const catalog = parameterString(parameters, 'champion_catalog_version', CATALOG_VERSION)
    const matching = scenarios.value.find(
      (item) =>
        item.best_of === format &&
        item.rules_profile_id === profileId &&
        item.champion_catalog_version === catalog,
    )
    activeScenarioId.value = matching?.scenario_id ?? scenarios.value[0]?.scenario_id ?? null
    assessment.value = null
    comparison.value = null
    comparisonError.value = null
    commandIssues.value = []
    undoStack.value = []
    error.value = null
    status.value = scenarios.value.length > 0 ? 'loading' : 'idle'
    binding.value = nextBinding ?? null
    savedSnapshot.value = JSON.stringify(scenarios.value)
  }

  function setBinding(next: DraftBinding | null): void {
    binding.value = next
  }

  function hasSavedScenario(scenarioId: string): boolean {
    try {
      const saved = JSON.parse(savedSnapshot.value) as DraftScenario[]
      return saved.some((item) => item.scenario_id === scenarioId)
    } catch {
      return false
    }
  }

  function nextScenarioId(): string {
    let index = scenarios.value.length + 1
    let candidate = `scenario-${index}`
    while (scenarios.value.some((item) => item.scenario_id === candidate)) {
      index += 1
      candidate = `scenario-${index}`
    }
    return candidate
  }

  async function duplicateScenario(api: Api): Promise<void> {
    const current = scenario.value
    if (!current || scenarios.value.length >= 4) return
    const copy: DraftScenario = clone(current)
    copy.scenario_id = nextScenarioId()
    copy.name = `${current.name} alternative`
    scenarios.value = [...scenarios.value, copy]
    activeScenarioId.value = copy.scenario_id
    undoStack.value = []
    comparison.value = null
    comparisonError.value = null
    binding.value = null
    await assess(api)
  }

  async function setActiveScenario(api: Api, scenarioId: string): Promise<void> {
    if (!scenarios.value.some((item) => item.scenario_id === scenarioId)) return
    activeScenarioId.value = scenarioId
    assessment.value = null
    commandIssues.value = []
    undoStack.value = []
    comparison.value = null
    comparisonError.value = null
    if (binding.value && hasSavedScenario(scenarioId)) {
      binding.value = {
        ...binding.value,
        scenario_digest: null,
        source_scenario_digest: null,
      }
    } else {
      binding.value = null
    }
    await assess(api)
  }

  function renameScenario(scenarioId: string, name: string): void {
    const trimmed = name.trim()
    if (!trimmed) return
    scenarios.value = scenarios.value.map((item) =>
      item.scenario_id === scenarioId ? { ...item, name: trimmed } : item,
    )
    comparison.value = null
    comparisonError.value = null
    prepareLocalScenarioBinding()
  }

  async function compareScenarios(
    api: Api,
    leftId: string,
    rightId: string,
  ): Promise<void> {
    const left = scenarios.value.find((item) => item.scenario_id === leftId)
    const right = scenarios.value.find((item) => item.scenario_id === rightId)
    if (!left || !right || leftId === rightId) return
    comparing.value = true
    comparisonError.value = null
    const saved = JSON.parse(savedSnapshot.value || '[]') as DraftScenario[]
    const savedLeft = saved.find((item) => item.scenario_id === leftId)
    const savedRight = saved.find((item) => item.scenario_id === rightId)
    const bothSaved =
      savedLeft !== undefined &&
      savedRight !== undefined &&
      JSON.stringify(savedLeft) === JSON.stringify(left) &&
      JSON.stringify(savedRight) === JSON.stringify(right)
    const comparisonBinding =
      bothSaved && binding.value
        ? {
            workspace_id: binding.value.workspace_id,
            revision: binding.value.revision,
            spec_digest: binding.value.spec_digest,
            instance_id: binding.value.instance_id,
            scenario_digest: null,
            source_scenario_digest: null,
          }
        : null
    try {
      comparison.value = await api.compareDrafts({
        left: clone(left),
        right: clone(right),
        binding: comparisonBinding,
      })
    } catch (caught) {
      comparisonError.value = asApiError(caught)
    } finally {
      comparing.value = false
    }
  }

  function clearComparison(): void {
    comparison.value = null
    comparisonError.value = null
  }

  function prepareLocalScenarioBinding(): void {
    if (!binding.value) return
    if (binding.value.source_scenario_digest) {
      binding.value = { ...binding.value, scenario_digest: null }
    } else {
      binding.value = null
    }
  }

  async function loadReferenceData(api: Api): Promise<void> {
    try {
      const [rulesProfile, draftCatalog] = await Promise.all([api.draftProfile(), api.draftCatalog()])
      profile.value = rulesProfile
      catalog.value = draftCatalog.champions
      catalogVersion.value = draftCatalog.catalog_version
    } catch (caught) {
      error.value = asApiError(caught)
      status.value = 'error'
    }
  }

  async function assess(api: Api): Promise<void> {
    const current = scenario.value
    if (!current) return
    const ticket = ++assessmentTicket
    status.value = 'loading'
    error.value = null
    try {
      const result = await api.assessDraft({ scenario: clone(current), binding: binding.value })
      if (ticket !== assessmentTicket) return
      assessment.value = result
      if (binding.value) {
        binding.value = {
          ...binding.value,
          scenario_digest: result.scenario_digest,
          source_scenario_digest:
            result.rule_context?.source_scenario_digest ??
            binding.value.source_scenario_digest ??
            result.scenario_digest,
        }
      }
      status.value = 'ready'
    } catch (caught) {
      if (ticket !== assessmentTicket) return
      error.value = asApiError(caught)
      status.value = 'error'
    }
  }

  async function apply(api: Api, command: DraftCommand): Promise<void> {
    const current = scenario.value
    if (!current || busy.value) return
    const ticket = ++commandTicket
    busy.value = true
    error.value = null
    const before = clone(current)
    try {
      const response = await api.applyDraft({ scenario: clone(current), command, binding: binding.value })
      if (ticket !== commandTicket) return
      const changed = JSON.stringify(response.scenario) !== JSON.stringify(before)
      if (changed) undoStack.value = [...undoStack.value, { scenarioId: before.scenario_id, scenario: before }]
      replaceActive(response.scenario)
      assessment.value = response.assessment
      commandIssues.value = response.command_issues
      if (binding.value) {
        binding.value = {
          ...binding.value,
          scenario_digest: response.assessment.scenario_digest,
          source_scenario_digest:
            response.assessment.rule_context?.source_scenario_digest ??
            binding.value.source_scenario_digest ??
            response.assessment.scenario_digest,
        }
      }
      status.value = 'ready'
    } catch (caught) {
      if (ticket !== commandTicket) return
      error.value = asApiError(caught)
      status.value = 'error'
    } finally {
      if (ticket === commandTicket) busy.value = false
    }
  }

  async function undo(api: Api): Promise<void> {
    const entry = undoStack.value[undoStack.value.length - 1]
    if (!entry) return
    undoStack.value = undoStack.value.slice(0, -1)
    replaceActive(clone(entry.scenario))
    commandIssues.value = []
    prepareLocalScenarioBinding()
    await assess(api)
  }

  function reset(api: Api): Promise<void> {
    return apply(api, { type: 'reset_plan' })
  }

  function setPools(api: Api, pools: ScenarioPool[]): Promise<void> {
    return apply(api, { type: 'set_pools', pools })
  }

  async function configureBestOf(api: Api, value: number): Promise<void> {
    const current = scenario.value
    const format = bestOf(value)
    if (!current || !format || current.best_of === format) return
    if (current.games.some((game) => game.status === 'completed')) {
      commandIssues.value = [
        {
          code: 'completed_game_locked',
          message: 'Reopen the completed game before changing the series format.',
          game_id: null,
          team_id: null,
          champion_id: null,
          projected: false,
        },
      ]
      return
    }
    const games: ScenarioGame[] = Array.from({ length: format }, (_, index) => {
      const existing = current.games.find((game) => game.game_number === index + 1)
      return (
        existing ?? {
          game_id: `game-${index + 1}`,
          game_number: index + 1,
          status: 'hypothetical',
          blue_team_id: current.team_ids[0]!,
          red_team_id: current.team_ids[1]!,
          selections: [],
        }
      )
    })
    undoStack.value = [...undoStack.value, { scenarioId: current.scenario_id, scenario: clone(current) }]
    replaceActive({ ...clone(current), best_of: format, games })
    commandIssues.value = []
    prepareLocalScenarioBinding()
    await assess(api)
  }

  /** Explicit save: scenario state goes into the workspace spec, then the normal revisioned PUT. */
  async function save(api: Api, record: WorkspaceRecord): Promise<WorkspaceRecord> {
    const spec = clone(record.spec)
    spec.scenarios = clone(scenarios.value)
    const active = scenario.value
    if (active) {
      for (const component of spec.components) {
        if (component.component_id !== 'draft.selection-board') continue
        component.parameters = {
          ...component.parameters,
          best_of: active.best_of,
          rules_profile_id: active.rules_profile_id,
          champion_catalog_version: active.champion_catalog_version,
        }
      }
    }
    const updated = await api.updateWorkspace(record.id, record.revision, spec)
    savedSnapshot.value = JSON.stringify(scenarios.value)
    const instanceId =
      spec.components.find((component) => component.component_id === 'draft.selection-board')
        ?.instance_id ?? null
    binding.value = {
      workspace_id: updated.id,
      revision: updated.revision,
      spec_digest: updated.content_digest,
      instance_id: instanceId,
      scenario_digest: null,
      source_scenario_digest: null,
    }
    await assess(api)
    return updated
  }

  function markSaved(record: WorkspaceRecord): void {
    savedSnapshot.value = JSON.stringify(scenarios.value)
    const instanceId =
      record.spec.components.find(
        (component) => component.component_id === 'draft.selection-board',
      )?.instance_id ?? null
    binding.value = {
      workspace_id: record.id,
      revision: record.revision,
      spec_digest: record.content_digest,
      instance_id: instanceId,
      scenario_digest: assessment.value?.scenario_digest ?? null,
      source_scenario_digest:
        assessment.value?.rule_context?.source_scenario_digest ??
        assessment.value?.scenario_digest ??
        null,
    }
  }

  return {
    scenarios,
    activeScenarioId,
    scenario,
    assessment,
    comparison,
    comparing,
    comparisonError,
    profile,
    catalog,
    catalogVersion,
    commandIssues,
    status,
    busy,
    error,
    binding,
    dirty,
    canUndo,
    availability,
    hasScenario,
    initialize,
    setBinding,
    duplicateScenario,
    setActiveScenario,
    renameScenario,
    compareScenarios,
    clearComparison,
    loadReferenceData,
    assess,
    apply,
    undo,
    reset,
    setPools,
    configureBestOf,
    save,
    markSaved,
  }
})