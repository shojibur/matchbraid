<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { Lock } from '@lucide/vue'
import { championPortrait, draftFrame } from '@/assets/interactive'
import ChampionIdentity from '@/components/ChampionIdentity.vue'
import TeamIdentity from '@/components/TeamIdentity.vue'

import type { Api } from '@/api/client'
import type { ComponentInstance, DraftScenario, ScenarioPool } from '@/api/client'
import type { FindingCapture } from '@/findings/findingCapture'
import { useApi } from '@/api/inject'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useDraftStore } from '@/stores/draft'
import ScenarioComparison from './ScenarioComparison.vue'

type Role = NonNullable<ScenarioPool['role']>
type Action = 'pick' | 'ban'

const props = withDefaults(
  defineProps<{
    instance: ComponentInstance
    state?: unknown
    scenario?: DraftScenario | null
    workspaceId?: string
  }>(),
  { workspaceId: '' },
)
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'scenario-updated': [scenario: DraftScenario]
  'save-finding': [capture: FindingCapture]
}>()

const api: Api = useApi()
const store = useDraftStore()

const selectedGameId = ref('')
const form = reactive<{ teamId: string; action: Action; championId: string; role: Role }>({
  teamId: '',
  action: 'pick',
  championId: '',
  role: 'top',
})
const poolForm = reactive<{ teamId: string; role: Role; championIds: string[] }>({
  teamId: '',
  role: 'top',
  championIds: [],
})
const comparisonOpen = ref(false)
const compareLeft = ref('')
const compareRight = ref('')
const championSearch = ref('')
const championOptions = computed(() => {
  const query = championSearch.value.trim().toLowerCase()
  if (!query) return store.catalog
  return store.catalog.filter(
    (champion) =>
      champion.name.toLowerCase().includes(query) ||
      champion.champion_id.toLowerCase().includes(query),
  )
})

const activeScenario = computed(() => store.scenario)
const games = computed(() => activeScenario.value?.games ?? [])
const game = computed(() => games.value.find((item) => item.game_id === selectedGameId.value) ?? null)
const gameAvailability = computed(() => (game.value ? store.availability.get(game.value.game_id) : undefined))
const editable = computed(() => game.value?.status === 'hypothetical')
const teamIds = computed(() =>
  game.value ? [game.value.blue_team_id, game.value.red_team_id] : (activeScenario.value?.team_ids ?? []),
)
const championName = (championId: string) =>
  store.catalog.find((champion) => champion.champion_id === championId)?.name ?? championId
const configuredBestOf = computed(() => {
  const value = props.instance.parameters.best_of
  return value === 1 || value === 3 || value === 5 ? value : (activeScenario.value?.best_of ?? 3)
})
const unavailable = computed(() => new Set(gameAvailability.value?.unavailable_champion_ids ?? []))
const gameIssues = computed(
  () => store.assessment?.issues.filter((issue) => issue.game_id === game.value?.game_id) ?? [],
)

watch(
  games,
  (next) => {
    if (!next.some((item) => item.game_id === selectedGameId.value)) selectedGameId.value = next[0]?.game_id ?? ''
  },
  { immediate: true },
)

watch(
  game,
  (current) => {
    if (!current) return
    const currentTeams = [current.blue_team_id, current.red_team_id]
    if (!currentTeams.includes(form.teamId)) form.teamId = current.blue_team_id
    if (!currentTeams.includes(poolForm.teamId)) poolForm.teamId = current.blue_team_id
  },
  { immediate: true },
)

watch(
  activeScenario,
  (current) => {
    if (current) emit('scenario-updated', current)
  },
  { deep: true },
)

function openComparison(): void {
  const current = store.activeScenarioId
  const other = store.scenarios.find((item) => item.scenario_id !== current)
  if (!current || !other) return
  compareLeft.value = current
  compareRight.value = other.scenario_id
  comparisonOpen.value = true
  void store.compareScenarios(api, compareLeft.value, compareRight.value)
}

function runComparison(): void {
  if (!compareLeft.value || !compareRight.value || compareLeft.value === compareRight.value) return
  void store.compareScenarios(api, compareLeft.value, compareRight.value)
}

function selections(teamId: string, action: Action) {
  return (game.value?.selections ?? []).filter((item) => item.team_id === teamId && item.action === action)
}

function championInitials(championId: string): string {
  const name = championName(championId)
  return name.split(/\s+/).map((part) => part[0]).join('').slice(0, 2).toUpperCase()
}

function teamLabel(teamId: string): string {
  if (!game.value) return teamId
  const side = teamId === game.value.blue_team_id ? 'Blue' : teamId === game.value.red_team_id ? 'Red' : 'Team'
  return `${side} · ${teamId}`
}

function poolAvailability(teamId: string, role: string) {
  return gameAvailability.value?.pools.find((pool) => pool.team_id === teamId && pool.role === role)
}

async function addSelection(): Promise<void> {
  if (!game.value || !form.championId || !editable.value) return
  await store.apply(api, {
    type: 'add_selection',
    game_id: game.value.game_id,
    team_id: form.teamId,
    action: form.action,
    champion_id: form.championId,
    role: form.action === 'pick' ? form.role : null,
  })
}

async function removeSelection(selectionId: string): Promise<void> {
  if (!game.value || !editable.value) return
  await store.apply(api, { type: 'remove_selection', game_id: game.value.game_id, selection_id: selectionId })
}

async function savePool(): Promise<void> {
  const current = activeScenario.value
  if (!current || poolForm.championIds.length === 0) return
  const pool: ScenarioPool = {
    team_id: poolForm.teamId,
    role: poolForm.role,
    champion_ids: [...new Set(poolForm.championIds)],
    source: 'coach_authored',
  }
  const pools = (current.pools ?? []).filter(
    (item) => !(item.team_id === pool.team_id && item.role === pool.role),
  )
  await store.setPools(api, [...pools, pool])
}

async function removePool(teamId: string, role: string): Promise<void> {
  const pools = (activeScenario.value?.pools ?? []).filter((item) => !(item.team_id === teamId && item.role === role))
  await store.setPools(api, pools)
}

function inspectEvidence(): void {
  const reference = store.assessment?.evidence_ref
  if (reference) emit('inspect-evidence', reference)
}
</script>

<template>
  <div class="flex flex-col gap-4" data-testid="draft-board">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <p class="text-sm font-medium">Coach-authored series plan</p>
        <p class="text-xs text-text-secondary" data-testid="draft-provenance">
          Hypothetical planning input — not historical evidence. Availability comes from the loaded rules profile.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Label for="draft-best-of" class="text-xs text-text-secondary">Best of</Label>
        <select
          id="draft-best-of"
          class="h-8 rounded-md border bg-transparent px-2 text-xs"
          :value="activeScenario?.best_of ?? configuredBestOf"
          :disabled="store.busy || games.some((item) => item.status === 'completed')"
          data-testid="draft-best-of"
          @change="store.configureBestOf(api, Number(($event.target as HTMLSelectElement).value))"
        >
          <option v-for="format in [1, 3, 5]" :key="format" :value="format" class="bg-elevated">Bo{{ format }}</option>
        </select>
        <Button
          variant="outline"
          size="sm"
          :disabled="!store.canUndo || store.busy"
          data-testid="draft-undo"
          @click="store.undo(api)"
        >
          Undo
        </Button>
        <Button
          variant="outline"
          size="sm"
          :disabled="!activeScenario || store.busy"
          data-testid="draft-reset"
          @click="store.reset(api)"
        >
          Reset plan
        </Button>
      </div>
    </div>

    <section class="flex flex-col gap-2 rounded-md border p-3" aria-label="Scenario branches">
      <div class="flex flex-wrap items-center gap-2">
        <Label for="scenario-select" class="text-xs text-text-secondary">Scenario</Label>
        <select
          id="scenario-select"
          class="h-8 rounded-md border bg-transparent px-2 text-xs"
          :value="store.activeScenarioId"
          data-testid="scenario-select"
          @change="store.setActiveScenario(api, ($event.target as HTMLSelectElement).value)"
        >
          <option v-for="item in store.scenarios" :key="item.scenario_id" :value="item.scenario_id" class="bg-elevated">
            {{ item.name }}
          </option>
        </select>
        <input
          class="h-8 min-w-40 rounded-md border bg-transparent px-2 text-xs"
          :value="activeScenario?.name ?? ''"
          aria-label="Scenario name"
          data-testid="scenario-name"
          @change="activeScenario && store.renameScenario(activeScenario.scenario_id, ($event.target as HTMLInputElement).value)"
        />
        <Button
          variant="outline"
          size="sm"
          :disabled="!activeScenario || store.scenarios.length >= 4 || store.busy"
          data-testid="scenario-duplicate"
          @click="store.duplicateScenario(api)"
        >
          Duplicate
        </Button>
        <Button
          variant="outline"
          size="sm"
          :disabled="store.scenarios.length < 2"
          data-testid="scenario-compare"
          @click="openComparison"
        >
          Compare
        </Button>
      </div>
      <p class="text-xs text-text-secondary">
        Duplicate creates an independent branch. Edits never affect another scenario.
      </p>
    </section>

    <p v-if="store.status === 'loading' && !store.assessment" role="status" class="text-sm text-text-secondary">
      Assessing the coach-authored scenario…
    </p>
    <p v-if="store.error" role="alert" class="text-sm text-error" data-testid="draft-error">
      {{ store.error.message }}
    </p>

    <div
      v-if="store.commandIssues.length"
      role="alert"
      class="rounded-md border border-error/50 bg-error/10 p-3 text-sm"
      data-testid="draft-command-issues"
    >
      <p class="font-medium">The last command was rejected; the scenario is unchanged.</p>
      <ul class="mt-1 flex flex-col gap-1 text-xs">
        <li v-for="issue in store.commandIssues" :key="`${issue.code}:${issue.game_id}:${issue.champion_id}`">
          <span class="font-mono">{{ issue.code }}</span> — {{ issue.message }}
          <span v-if="issue.projected" class="text-warning">(projected restriction)</span>
        </li>
      </ul>
    </div>

    <div role="tablist" aria-label="Planned games" class="flex flex-wrap gap-2">
      <Button
        v-for="item in games"
        :key="item.game_id"
        role="tab"
        size="sm"
        :aria-selected="item.game_id === selectedGameId"
        :variant="item.game_id === selectedGameId ? 'secondary' : 'ghost'"
        :data-testid="`draft-game-tab-${item.game_id}`"
        @click="selectedGameId = item.game_id"
      >
        Game {{ item.game_number }}
        <Badge :variant="item.status === 'completed' ? 'default' : 'outline'">
          {{ item.status === 'completed' ? 'Completed' : 'Hypothetical' }}
        </Badge>
      </Button>
    </div>

    <template v-if="game">
      <section class="flex flex-col gap-3 rounded-lg border p-3" aria-label="Selected game" data-testid="draft-game">
        <header class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 class="text-sm font-medium">Game {{ game.game_number }}</h4>
            <p class="text-xs text-text-secondary">
              {{ teamLabel(game.blue_team_id) }} vs {{ teamLabel(game.red_team_id) }}
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <Badge :variant="game.status === 'completed' ? 'default' : 'outline'" data-testid="draft-game-status">
              {{ game.status === 'completed' ? 'Completed · confirmed locks' : 'Hypothetical · editable' }}
            </Badge>
            <Button
              v-if="game.status === 'hypothetical'"
              variant="outline"
              size="sm"
              :disabled="store.busy"
              data-testid="draft-mark-completed"
              @click="store.apply(api, { type: 'mark_completed', game_id: game.game_id })"
            >
              Mark complete
            </Button>
            <Button
              v-else
              variant="outline"
              size="sm"
              :disabled="store.busy"
              data-testid="draft-reopen-latest"
              @click="store.apply(api, { type: 'reopen_latest_completed' })"
            >
              Reopen latest completed
            </Button>
            <Button
              variant="ghost"
              size="sm"
              :disabled="!editable || store.busy || (game.selections?.length ?? 0) === 0"
              data-testid="draft-clear-game"
              @click="store.apply(api, { type: 'clear_game', game_id: game.game_id })"
            >
              Clear game
            </Button>
          </div>
        </header>

        <div v-if="gameIssues.length" class="rounded-md border border-warning/50 bg-warning/10 p-2 text-xs" data-testid="draft-game-issues">
          <p class="font-medium">Rule findings for this game</p>
          <ul class="list-disc pl-5">
            <li v-for="issue in gameIssues" :key="`${issue.code}:${issue.team_id}:${issue.champion_id}`">
              <span class="font-mono">{{ issue.code }}</span> — {{ issue.message }}
            </li>
          </ul>
        </div>

        <div class="grid gap-3 md:grid-cols-2">
          <section v-for="teamId in teamIds" :key="teamId" class="flex flex-col gap-2 rounded-md border p-2">
            <h5 class="text-xs font-medium">
              <TeamIdentity :team-id="teamId" :name="teamLabel(teamId)" />
            </h5>
            <div>
              <p class="text-xs text-text-secondary">Picks</p>
              <ul class="flex flex-col gap-1" :data-testid="`draft-picks-${teamId}`">
                <li
                  v-for="selection in selections(teamId, 'pick')"
                  :key="selection.selection_id"
                  class="relative flex items-center justify-between gap-2 overflow-hidden rounded-lg border border-teal-400/30 bg-gradient-to-br from-teal-500/15 to-transparent p-2 text-xs shadow-sm"
                  :data-testid="`draft-selection-${selection.selection_id}`"
                >
                  <img
                    :src="draftFrame('pick')"
                    alt=""
                    aria-hidden="true"
                    class="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-20"
                  />
                  <span class="relative flex min-w-0 items-center gap-2">
                    <img
                      v-if="championPortrait(selection.champion_id)"
                      :src="championPortrait(selection.champion_id) ?? ''"
                      alt=""
                      aria-hidden="true"
                      class="size-9 shrink-0 rounded-md border border-teal-300/40 object-cover"
                    />
                    <span v-else class="flex size-9 shrink-0 items-center justify-center rounded-md bg-teal-400/20 text-xs font-semibold text-teal-200">
                      {{ championInitials(selection.champion_id) }}
                    </span>
                    <span class="min-w-0">
                      <span class="block truncate font-medium">{{ championName(selection.champion_id) }}</span>
                      <span class="font-mono text-text-secondary">{{ selection.role ?? 'unassigned' }}</span>
                    </span>
                  </span>
                  <Button
                    v-if="editable"
                    variant="ghost"
                    size="xs"
                    :data-testid="`remove-selection-${selection.selection_id}`"
                    @click="removeSelection(selection.selection_id)"
                  >
                    Remove
                  </Button>
                </li>
                <li v-if="selections(teamId, 'pick').length === 0" class="text-xs text-text-secondary">No picks.</li>
              </ul>
            </div>
            <div>
              <p class="text-xs text-text-secondary">Standard bans</p>
              <ul class="flex flex-col gap-1" :data-testid="`draft-bans-${teamId}`">
                <li
                  v-for="selection in selections(teamId, 'ban')"
                  :key="selection.selection_id"
                  class="relative flex items-center justify-between gap-2 overflow-hidden rounded-lg border border-red-400/30 bg-red-950/20 p-2 text-xs"
                  :data-testid="`draft-selection-${selection.selection_id}`"
                >
                  <img
                    :src="draftFrame('ban')"
                    alt=""
                    aria-hidden="true"
                    class="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-20"
                  />
                  <span class="relative flex items-center gap-2">
                    <img
                      v-if="championPortrait(selection.champion_id)"
                      :src="championPortrait(selection.champion_id) ?? ''"
                      alt=""
                      aria-hidden="true"
                      class="size-9 shrink-0 rounded-md border border-red-300/40 object-cover grayscale"
                    />
                    <span v-else class="flex size-8 items-center justify-center rounded-md bg-red-400/10 text-xs font-semibold text-red-200">
                      {{ championInitials(selection.champion_id) }}
                    </span>
                    <span class="text-text-secondary line-through">{{ championName(selection.champion_id) }}</span>
                    <Lock class="size-3 text-red-300/70" aria-hidden="true" />
                  </span>
                  <Button
                    v-if="editable"
                    variant="ghost"
                    size="xs"
                    :data-testid="`remove-selection-${selection.selection_id}`"
                    @click="removeSelection(selection.selection_id)"
                  >
                    Remove
                  </Button>
                </li>
                <li v-if="selections(teamId, 'ban').length === 0" class="text-xs text-text-secondary">No bans.</li>
              </ul>
            </div>
          </section>
        </div>

        <form
          v-if="editable"
          class="grid gap-2 rounded-md border p-2 sm:grid-cols-2 lg:grid-cols-5"
          data-testid="draft-add-form"
          @submit.prevent="addSelection"
        >
          <div class="flex flex-col gap-1 sm:col-span-2 lg:col-span-5">
            <Label for="draft-champion-search" class="text-xs">Find champion</Label>
            <Input
              id="draft-champion-search"
              v-model="championSearch"
              placeholder="Filter the 80-champion synthetic catalog"
              class="h-8 text-xs"
              data-testid="draft-champion-search"
            />
            <div
              class="grid max-h-48 grid-cols-2 gap-1 overflow-auto rounded-md border p-2 sm:grid-cols-3 lg:grid-cols-5"
              data-testid="draft-champion-grid"
            >
              <button
                v-for="champion in championOptions"
                :key="champion.champion_id"
                type="button"
                class="rounded-md border p-1.5 text-left text-xs transition-colors"
                :class="form.championId === champion.champion_id ? 'border-brand bg-elevated' : 'border-transparent hover:border-brand/40'"
                :disabled="unavailable.has(champion.champion_id)"
                :aria-pressed="form.championId === champion.champion_id"
                :data-testid="`draft-champion-${champion.champion_id}`"
                @click="form.championId = champion.champion_id"
              >
                <ChampionIdentity :champion-id="champion.champion_id" :name="champion.name" />
              </button>
              <p v-if="championOptions.length === 0" class="col-span-full text-xs text-text-secondary">
                No champions match this filter.
              </p>
            </div>
          </div>
          <div class="flex flex-col gap-1">
            <Label for="draft-add-team" class="text-xs">Team</Label>
            <select id="draft-add-team" v-model="form.teamId" class="h-8 rounded-md border bg-transparent px-2 text-xs" data-testid="draft-add-team">
              <option v-for="teamId in teamIds" :key="teamId" :value="teamId" class="bg-elevated">{{ teamLabel(teamId) }}</option>
            </select>
          </div>
          <div class="flex flex-col gap-1">
            <Label for="draft-add-action" class="text-xs">Action</Label>
            <select id="draft-add-action" v-model="form.action" class="h-8 rounded-md border bg-transparent px-2 text-xs" data-testid="draft-add-action">
              <option value="pick" class="bg-elevated">Pick</option>
              <option value="ban" class="bg-elevated">Standard ban</option>
            </select>
          </div>
          <div class="flex flex-col gap-1">
            <Label for="draft-add-champion" class="text-xs">Champion</Label>
            <select
              id="draft-add-champion"
              v-model="form.championId"
              class="h-8 rounded-md border bg-transparent px-2 text-xs"
              data-testid="draft-add-champion"
            >
              <option value="" disabled class="bg-elevated">Select a champion</option>
              <option v-for="champion in championOptions" :key="champion.champion_id" :value="champion.champion_id" class="bg-elevated">
                {{ champion.name }}{{ unavailable.has(champion.champion_id) ? ' — unavailable' : '' }}
              </option>
              <option v-if="championOptions.length === 0" disabled class="bg-elevated">
                No champions match this filter
              </option>
            </select>
          </div>
          <div class="flex flex-col gap-1">
            <Label for="draft-add-role" class="text-xs">Role (picks)</Label>
            <select
              id="draft-add-role"
              v-model="form.role"
              class="h-8 rounded-md border bg-transparent px-2 text-xs"
              :disabled="form.action === 'ban'"
              data-testid="draft-add-role"
            >
              <option v-for="role in ['top', 'jungle', 'middle', 'bottom', 'support']" :key="role" :value="role" class="bg-elevated">
                {{ role }}
              </option>
            </select>
          </div>
          <div class="flex items-end">
            <Button type="submit" size="sm" :disabled="!form.championId || store.busy" data-testid="draft-add-selection">
              Add selection
            </Button>
          </div>
          <div
            v-if="form.championId"
            class="flex items-center gap-3 rounded-md border bg-elevated/60 p-2 sm:col-span-2 lg:col-span-5"
            data-testid="draft-selected-champion"
          >
            <ChampionIdentity
              :champion-id="form.championId"
              :name="championName(form.championId)"
              :role="form.action === 'pick' ? form.role : null"
              size="md"
            />
            <span class="text-xs text-text-secondary">
              Selected for {{ form.action === 'pick' ? 'pick' : 'ban' }} · {{ teamLabel(form.teamId) }}
            </span>
          </div>
        </form>
        <p v-else class="text-xs text-text-secondary" data-testid="draft-locked-note">
          Completed games are immutable. Reopen the latest completed game to edit it.
        </p>
      </section>

      <section class="grid gap-3 lg:grid-cols-3" aria-label="Fearless availability">
        <div class="rounded-md border p-2" data-testid="draft-confirmed-locks">
          <h5 class="text-xs font-medium">Confirmed Fearless locks</h5>
          <p class="text-xs text-text-secondary">Picks from completed earlier games.</p>
          <ul class="mt-1 flex flex-wrap gap-1">
            <li v-for="championId in gameAvailability?.confirmed_fearless_champion_ids ?? []" :key="championId">
              <Badge variant="default">
                <span class="inline-flex items-center gap-1"><Lock class="size-3" aria-hidden="true" />{{ championName(championId) }}</span>
              </Badge>
            </li>
          </ul>
          <p v-if="!(gameAvailability?.confirmed_fearless_champion_ids.length)" class="mt-1 text-xs text-text-secondary">None.</p>
        </div>
        <div class="rounded-md border p-2" data-testid="draft-projected-locks">
          <h5 class="text-xs font-medium">Projected Fearless locks</h5>
          <p class="text-xs text-text-secondary">Picks from earlier hypothetical games.</p>
          <ul class="mt-1 flex flex-wrap gap-1">
            <li v-for="championId in gameAvailability?.projected_fearless_champion_ids ?? []" :key="championId">
              <Badge variant="outline">
                <span class="inline-flex items-center gap-1"><Lock class="size-3" aria-hidden="true" />{{ championName(championId) }}</span>
              </Badge>
            </li>
          </ul>
          <p v-if="!(gameAvailability?.projected_fearless_champion_ids.length)" class="mt-1 text-xs text-text-secondary">None.</p>
        </div>
        <div class="rounded-md border p-2" data-testid="draft-available-champions">
          <h5 class="text-xs font-medium">Available champions ({{ gameAvailability?.available_champion_ids.length ?? 0 }})</h5>
          <p class="text-xs text-text-secondary">Legal for the next selection in this game.</p>
          <p class="mt-1 text-xs text-text-secondary">
            {{ (gameAvailability?.available_champion_ids ?? []).map(championName).join(', ') || 'None' }}
          </p>
        </div>
      </section>

      <section class="flex flex-col gap-2 rounded-lg border p-3" aria-label="Coach-authored champion pools" data-testid="draft-pools">
        <header>
          <h4 class="text-sm font-medium">Coach-authored champion pools</h4>
          <p class="text-xs text-text-secondary">
            Coach-entered pools only — not historical/observed pools. Depletion applies the active rules.
          </p>
        </header>
        <ul class="flex flex-col gap-1">
          <li
            v-for="pool in activeScenario?.pools ?? []"
            :key="`${pool.team_id}:${pool.role}`"
            class="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2 text-xs"
            :data-testid="`draft-pool-${pool.team_id}-${pool.role}`"
          >
            <div>
              <span class="font-medium">{{ teamLabel(pool.team_id) }} · {{ pool.role }}</span>
              <span class="ml-2 text-text-secondary">
                {{ pool.champion_ids.map(championName).join(', ') || 'Empty pool' }}
              </span>
            </div>
            <div class="flex items-center gap-2">
              <Badge
                :variant="poolAvailability(pool.team_id, pool.role)?.depleted ? 'destructive' : 'outline'"
                :data-testid="`draft-pool-status-${pool.team_id}-${pool.role}`"
              >
                {{ poolAvailability(pool.team_id, pool.role)?.depleted ? 'Depleted' : 'Available' }}
              </Badge>
              <span class="font-mono text-text-secondary">
                {{ poolAvailability(pool.team_id, pool.role)?.remaining_champion_ids.length ?? pool.champion_ids.length }}
                / {{ pool.champion_ids.length }} remaining
              </span>
              <Button
                variant="ghost"
                size="xs"
                :data-testid="`remove-pool-${pool.team_id}-${pool.role}`"
                @click="removePool(pool.team_id, pool.role)"
              >
                Remove
              </Button>
            </div>
          </li>
          <li v-if="!(activeScenario?.pools?.length)" class="text-xs text-text-secondary">No coach-authored pools yet.</li>
        </ul>
        <form class="grid gap-2 sm:grid-cols-[1fr_1fr_2fr_auto]" data-testid="draft-pool-form" @submit.prevent="savePool">
          <div class="flex flex-col gap-1">
            <Label for="pool-team" class="text-xs">Team</Label>
            <select id="pool-team" v-model="poolForm.teamId" class="h-8 rounded-md border bg-transparent px-2 text-xs" data-testid="pool-team">
              <option v-for="teamId in teamIds" :key="teamId" :value="teamId" class="bg-elevated">{{ teamLabel(teamId) }}</option>
            </select>
          </div>
          <div class="flex flex-col gap-1">
            <Label for="pool-role" class="text-xs">Role</Label>
            <select id="pool-role" v-model="poolForm.role" class="h-8 rounded-md border bg-transparent px-2 text-xs" data-testid="pool-role">
              <option v-for="role in ['top', 'jungle', 'middle', 'bottom', 'support']" :key="role" :value="role" class="bg-elevated">
                {{ role }}
              </option>
            </select>
          </div>
          <div class="flex flex-col gap-1">
            <Label for="pool-champions" class="text-xs">Champions (multi-select)</Label>
            <select
              id="pool-champions"
              v-model="poolForm.championIds"
              multiple
              class="min-h-20 rounded-md border bg-transparent px-2 py-1 text-xs"
              data-testid="pool-champions"
            >
              <option v-for="champion in championOptions" :key="champion.champion_id" :value="champion.champion_id" class="bg-elevated">
                {{ champion.name }}
              </option>
            </select>
          </div>
          <div class="flex items-end">
            <Button type="submit" size="sm" :disabled="store.busy || poolForm.championIds.length === 0" data-testid="pool-save">
              Save pool
            </Button>
          </div>
        </form>
      </section>

      <div class="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" :disabled="!store.assessment" data-testid="draft-evidence" @click="inspectEvidence">
          Rule evidence
        </Button>
        <span v-if="store.dirty" class="text-xs text-warning" data-testid="draft-unsaved">Unsaved scenario changes</span>
      </div>
    </template>
    <p v-else class="text-sm text-text-secondary" data-testid="draft-empty">No draft scenario is available in this workspace.</p>


    <section v-if="comparisonOpen" class="flex flex-col gap-2" aria-label="Scenario comparison">
      <div class="flex flex-wrap items-end gap-2 rounded-md border p-3">
        <div class="flex flex-col gap-1">
          <Label for="compare-left" class="text-xs text-text-secondary">Left scenario</Label>
          <select
            id="compare-left"
            v-model="compareLeft"
            class="h-8 rounded-md border bg-transparent px-2 text-xs"
            data-testid="compare-left"
            @change="runComparison"
          >
            <option v-for="item in store.scenarios" :key="item.scenario_id" :value="item.scenario_id" class="bg-elevated">
              {{ item.name }}
            </option>
          </select>
        </div>
        <div class="flex flex-col gap-1">
          <Label for="compare-right" class="text-xs text-text-secondary">Right scenario</Label>
          <select
            id="compare-right"
            v-model="compareRight"
            class="h-8 rounded-md border bg-transparent px-2 text-xs"
            data-testid="compare-right"
            @change="runComparison"
          >
            <option v-for="item in store.scenarios" :key="item.scenario_id" :value="item.scenario_id" class="bg-elevated">
              {{ item.name }}
            </option>
          </select>
        </div>
        <Button variant="outline" size="sm" :disabled="store.comparing" data-testid="comparison-run" @click="runComparison">
          {{ store.comparing ? 'Comparing…' : 'Run comparison' }}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          data-testid="comparison-close"
          @click="comparisonOpen = false; store.clearComparison()"
        >
          Close
        </Button>
      </div>
      <p v-if="store.comparisonError" role="alert" class="text-sm text-error">
        {{ store.comparisonError.message }}
      </p>
      <ScenarioComparison
        v-if="store.comparison"
        :comparison="store.comparison"
        :champions="store.catalog"
        :workspace-id="workspaceId"
        :instance-id="instance.instance_id"
        @inspect-evidence="emit('inspect-evidence', $event)"
        @save-finding="emit('save-finding', $event)"
      />
    </section>
  </div>
</template>
