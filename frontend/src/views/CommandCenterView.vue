<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { ApiError, type GameId, type Metric } from '@/api/client'
import { useApi } from '@/api/inject'
import DataQualityIndicator from '@/components/DataQualityIndicator.vue'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import { emptyStateArt } from '@/assets/interactive'
import PageHero from '@/components/hero/PageHero.vue'
import HeroBackdrop from '@/components/hero/HeroBackdrop.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'
import { availabilityPresentation, formatTimestamp, gameNames, validationPresentation } from '@/components/status'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAsync } from '@/composables/useAsync'
import { useConnectionStore } from '@/stores/connection'
import { useUiStore } from '@/stores/ui'

const api = useApi()
const router = useRouter()
const ui = useUiStore()
const connection = useConnectionStore()

const selectedToolId = ref('')
const newTitle = ref('')
const creating = ref(false)
const createError = ref<ApiError | null>(null)

const games = useAsync(() => api.games())
const dataset = useAsync(() => api.datasetStatus(ui.selectedGame))
const tools = useAsync(() => api.predefinedTools(ui.selectedGame))
const workspaces = useAsync(() => api.listWorkspaces({ game: ui.selectedGame }))
const metrics = useAsync(() => api.metrics(ui.selectedGame))
const preparations = useAsync(() => api.listPreparations())

watch(
  () => ui.selectedGame,
  () => {
    selectedToolId.value = ''
    void dataset.reload()
    void tools.reload()
    void workspaces.reload()
    void metrics.reload()
    void preparations.reload()
  },
)

const activeMode = computed(() => connection.system?.data_mode ?? 'synthetic')
const modeDescription = computed(() =>
  activeMode.value === 'grid_metadata'
    ? 'Start or resume coaching preparation. Only validated metadata capabilities run, using the owner-attested normalized export.'
    : 'Start or resume coaching preparation. Only implemented capabilities run, and in this mode every result comes from independently authored synthetic data.',
)
const heroImage = computed(() =>
  ui.selectedGame === 'valorant'
    ? '/assets/matchbraid/valorant-command-center.webp'
    : '/assets/matchbraid/lol-command-center.webp',
)
const heroPosition = computed(() => (ui.selectedGame === 'valorant' ? 'left center' : 'right center'))
const metricIcons: Record<string, string> = {
  'val.map.outcome-counts.v1': '/assets/matchbraid/interactive/roles/objective-1.png',
  'val.agent.composition.v1': '/assets/matchbraid/interactive/roles/objective-2.png',
  'val.round.side-performance.v1': '/assets/matchbraid/interactive/roles/objective-3.png',
  'val.ability-casts.v1': '/assets/matchbraid/interactive/roles/objective-4.png',
  'val.operator-events.v1': '/assets/matchbraid/interactive/roles/objective-5.png',
}
interface ModuleCard {
  title: string
  description: string
  image: string
  action: 'fearless' | 'studio' | 'prepare' | 'drills' | 'playbook' | 'brief' | 'valorant_utility'
}

const moduleLinks: ModuleCard[] = [
  {
    title: 'Fearless Draft Lab',
    description: 'Plan legal series branches and compare scenario states.',
    image: '/assets/matchbraid/fearless-draft.webp',
    action: 'fearless',
  },
  {
    title: 'Braid Studio',
    description: 'Draft a workspace from a coaching request or revise one.',
    image: '/assets/matchbraid/braid-studio.webp',
    action: 'studio',
  },
  {
    title: 'Match Preparation',
    description: 'Connect scouting, drills, strategies, and a Coach Brief.',
    image: '/assets/matchbraid/match-preparation.webp',
    action: 'prepare',
  },
  {
    title: 'Decision Drills',
    description: 'Rehearse decisions before revealing recorded synthetic events.',
    image: '/assets/matchbraid/decision-drills.webp',
    action: 'drills',
  },
  {
    title: 'Strategy Playbook',
    description: 'Keep reusable strategies, evidence snapshots, and drills together.',
    image: '/assets/matchbraid/strategy-playbook.webp',
    action: 'playbook',
  },
  {
    title: 'Coach Brief',
    description: 'Open preparation and finish a printable briefing.',
    image: '/assets/matchbraid/coach-brief.webp',
    action: 'brief',
  },
  {
    title: 'VALORANT Utility Explorer',
    description: 'Inspect synthetic cast locations, density, and regions.',
    image: '/assets/matchbraid/valorant-command-center.webp',
    action: 'valorant_utility',
  },
]

async function openModule(module: ModuleCard): Promise<void> {
  if (module.action === 'studio') {
    await router.push({ name: 'studio' })
    return
  }
  if (module.action === 'prepare') {
    await router.push({ name: 'prepare' })
    return
  }
  if (module.action === 'drills') {
    await router.push({ name: 'drills' })
    return
  }
  if (module.action === 'playbook') {
    await router.push({ name: 'playbook' })
    return
  }
  if (module.action === 'brief') {
    const preferred =
      recentPreparations.value.find((item) => item.status === 'ready') ??
      recentPreparations.value[0] ??
      preparations.data.value?.items[0]
    if (preferred) {
      await router.push({
        name: preferred.status === 'ready' ? 'preparation-brief-present' : 'preparation-brief',
        params: { id: preferred.session_id },
      })
      return
    }
    await router.push({ name: 'prepare' })
    return
  }

  const targetGame: GameId = module.action === 'valorant_utility' ? 'valorant' : 'lol'
  const matchKeyword = module.action === 'valorant_utility' ? 'utility' : 'fearless'
  const fallbackToolId = module.action === 'valorant_utility' ? 'val-ability-casts' : 'lol-fearless-draft-lab'
  const fallbackTitle = module.action === 'valorant_utility' ? 'VALORANT Utility Review' : 'Fearless Draft Plan'

  if (ui.selectedGame !== targetGame) {
    ui.selectGame(targetGame)
  }
  try {
    const listed = await api.listWorkspaces({ game: targetGame })
    const existing = listed.items.find((item) => item.title.toLowerCase().includes(matchKeyword))
    if (existing) {
      await router.push({ name: 'workspace', params: { id: existing.id } })
      return
    }
  } catch {
    // Fall through to pre-selecting the predefined tool below.
  }
  await tools.reload()
  selectedToolId.value = fallbackToolId
  if (!newTitle.value.trim()) newTitle.value = fallbackTitle
  document.getElementById('new-workspace-card')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}
const selectedTool = computed(() => tools.data.value?.find((tool) => tool.tool_id === selectedToolId.value))
const recentPreparations = computed(() =>
  (preparations.data.value?.items ?? [])
    .filter((item) => item.game === ui.selectedGame)
    .slice(0, 3),
)
const canCreate = computed(() => !!selectedTool.value && newTitle.value.trim().length > 0 && !creating.value)

function selectGame(game: GameId): void {
  ui.selectGame(game)
}

function availability(metric: Metric) {
  return activeMode.value === 'grid_metadata' ? metric.availability.metadata : metric.availability.synthetic
}

function availabilityLabel(metric: Metric): string {
  const value = availability(metric)
  const prefix = activeMode.value === 'grid_metadata' ? 'Metadata' : 'Synthetic'
  return `${prefix}: ${availabilityPresentation[value]?.label ?? value}`
}

async function createWorkspace(): Promise<void> {
  const tool = selectedTool.value
  if (!tool) return
  creating.value = true
  createError.value = null
  try {
    const spec = structuredClone(tool.spec)
    spec.workspace.title = newTitle.value.trim()
    const record = await api.createWorkspace(spec)
    await router.push({ name: 'workspace', params: { id: record.id } })
  } catch (caught) {
    createError.value = caught instanceof ApiError ? caught : null
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHero
      :image="heroImage"
      :position="heroPosition"
      eyebrow="MatchBraid · Game intelligence"
      title="Command Center"
      :description="modeDescription"
    />

    <section aria-labelledby="game-heading" class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-3">
        <h2 id="game-heading" class="text-sm font-medium text-text-secondary">Game</h2>
        <LoadingState v-if="games.status.value === 'loading'" label="Loading registered games" />
        <ErrorState v-else-if="games.status.value === 'error'" title="Games could not be loaded" :error="games.error.value" :retry="games.reload" />
        <div v-else class="flex gap-2" role="radiogroup" aria-label="Supported game">
          <Button
            v-for="game in games.data.value ?? []"
            :key="game.game_id"
            role="radio"
            :aria-checked="ui.selectedGame === game.game_id"
            :variant="ui.selectedGame === game.game_id ? 'default' : 'outline'"
            :data-testid="`game-${game.game_id}`"
            @click="selectGame(game.game_id)"
          >
            {{ game.name }}
            <span class="text-xs opacity-80">({{ game.priority }})</span>
          </Button>
        </div>
      </div>
    </section>

    <div class="grid gap-4 lg:grid-cols-3">
      <Card class="lg:col-span-2">
        <CardHeader>
          <CardTitle>Saved workspaces · {{ gameNames[ui.selectedGame] }}</CardTitle>
          <CardDescription>Stored locally until explicitly deleted. Validation is recomputed on every load.</CardDescription>
        </CardHeader>
        <CardContent>
          <LoadingState v-if="workspaces.status.value === 'loading'" label="Loading workspaces" />
          <ErrorState v-else-if="workspaces.status.value === 'error'" title="Workspaces could not be loaded" :error="workspaces.error.value" :retry="workspaces.reload" />
          <EmptyState
            v-else-if="!workspaces.data.value?.items.length"
            title="No saved workspaces yet"
            description="Create one from a predefined tool to get started."
            :image="emptyStateArt.workspaces"
          />
          <ul v-else class="divide-y" data-testid="workspace-list">
            <li v-for="item in workspaces.data.value?.items ?? []" :key="item.id" class="flex flex-wrap items-center justify-between gap-2 py-3">
              <div class="min-w-0">
                <RouterLink :to="{ name: 'workspace', params: { id: item.id } }" class="font-medium hover:underline">
                  {{ item.title }}
                </RouterLink>
                <p class="font-mono text-xs text-text-secondary">
                  revision {{ item.revision }} · updated {{ formatTimestamp(item.updated_at) }}
                </p>
              </div>
              <StatusIndicator
                :tone="validationPresentation[item.validation_status].tone"
                :label="validationPresentation[item.validation_status].label"
              />
            </li>
          </ul>
        </CardContent>
      </Card>

      <Card id="new-workspace-card">
        <CardHeader>
          <CardTitle>New workspace</CardTitle>
          <CardDescription>Start from a predefined tool. No AI is involved.</CardDescription>
        </CardHeader>
        <CardContent>
          <form class="flex flex-col gap-3" @submit.prevent="createWorkspace">
            <div class="flex flex-col gap-1.5">
              <Label for="tool">Predefined tool</Label>
              <select
                id="tool"
                v-model="selectedToolId"
                class="h-9 rounded-md border bg-transparent px-3 text-sm"
                data-testid="tool-select"
                :disabled="tools.status.value !== 'ready'"
              >
                <option value="" disabled>Select a tool</option>
                <option v-for="tool in tools.data.value ?? []" :key="tool.tool_id" :value="tool.tool_id" class="bg-elevated">
                  {{ tool.title }} — {{ validationPresentation[tool.validation_status].label }}
                </option>
              </select>
              <p v-if="selectedTool" class="text-xs text-text-secondary">{{ selectedTool.description }}</p>
            </div>
            <div class="flex flex-col gap-1.5">
              <Label for="title">Workspace title</Label>
              <Input id="title" v-model="newTitle" maxlength="120" placeholder="e.g. Opponent review" data-testid="title-input" />
            </div>
            <Button type="submit" :disabled="!canCreate" data-testid="create-workspace">
              {{ creating ? 'Creating…' : 'Create workspace' }}
            </Button>
            <ErrorState v-if="createError" title="The workspace was not created" :error="createError">
              <ul class="list-disc pl-5 text-xs text-text-secondary">
                <li v-for="issue in createError.issues" :key="`${issue.code}:${issue.field_path}`">{{ issue.message }}</li>
              </ul>
            </ErrorState>
          </form>
        </CardContent>
      </Card>
    </div>

    <HeroBackdrop
      image="/assets/matchbraid/brand-hero.webp"
      position="center 55%"
      compact
      label="Start here"
      data-testid="quick-start"
    >
      <div class="flex flex-col gap-4 p-5" data-testid="preparation-entry">
        <div>
          <h2 class="text-lg font-semibold text-white">Start or resume preparation</h2>
          <p class="mt-1 max-w-3xl text-sm text-white/80">
            Connect scouting, Fearless draft branches, drills, strategies, and a printable Coach Brief. Every result comes from synthetic fixtures, and AI is optional.
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <RouterLink :to="{ name: 'prepare' }" :class="buttonVariants({ size: 'sm' })" data-testid="home-prepare-link">
            Open Match Preparation
          </RouterLink>
          <RouterLink :to="{ name: 'builder' }" :class="buttonVariants({ variant: 'outline', size: 'sm' })" data-testid="home-builder-link">
            Visual builder
          </RouterLink>
          <RouterLink :to="{ name: 'studio' }" :class="buttonVariants({ variant: 'outline', size: 'sm' })">
            Braid Studio
          </RouterLink>
          <RouterLink :to="{ name: 'drills' }" :class="buttonVariants({ variant: 'outline', size: 'sm' })" data-testid="home-drills-link">
            Decision Drills
          </RouterLink>
          <RouterLink :to="{ name: 'playbook' }" :class="buttonVariants({ variant: 'outline', size: 'sm' })" data-testid="home-playbook-link">
            Strategy Playbook
          </RouterLink>
        </div>
        <LoadingState v-if="preparations.status.value === 'loading'" label="Loading preparation sessions" />
        <ErrorState
          v-else-if="preparations.status.value === 'error'"
          title="Preparation sessions could not be loaded"
          :error="preparations.error.value"
          :retry="preparations.reload"
        />
        <div v-else-if="recentPreparations.length > 0" class="flex flex-col gap-2">
          <h3 class="text-xs font-medium text-white/75">Recent {{ gameNames[ui.selectedGame] }} preparation</h3>
          <ul class="divide-y rounded-md border border-white/15 bg-black/30" data-testid="recent-preparations">
            <li
              v-for="session in recentPreparations"
              :key="session.session_id"
              class="flex flex-wrap items-center justify-between gap-2 p-3"
            >
              <div class="min-w-0">
                <RouterLink
                  :to="{ name: 'preparation', params: { id: session.session_id } }"
                  class="text-sm font-medium text-white hover:underline"
                >
                  {{ session.title }}
                </RouterLink>
                <p class="text-xs text-white/70">
                  {{ session.our_team }} vs {{ session.opponent }} · Bo{{ session.best_of }} ·
                  {{ session.planned_match_date }}
                </p>
              </div>
              <StatusIndicator
                :tone="session.status === 'ready' ? 'success' : 'neutral'"
                :label="session.status === 'ready' ? 'Ready' : 'Draft'"
              />
            </li>
          </ul>
        </div>
        <p v-else class="text-sm text-white/75">
          No saved preparation for this game yet. Create one to connect scouting, draft plans, and a brief.
        </p>
      </div>
    </HeroBackdrop>

    <section aria-labelledby="module-discovery" class="flex flex-col gap-3">
      <div>
        <h2 id="module-discovery" class="text-lg font-semibold tracking-tight">Explore modules</h2>
        <p class="text-sm text-text-secondary">Jump directly into any coaching workflow.</p>
      </div>
      <div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <button
          v-for="module in moduleLinks"
          :key="module.title"
          type="button"
          class="group relative min-h-36 overflow-hidden rounded-xl border bg-elevated text-left shadow-sm transition-colors hover:border-brand/60"
          :data-testid="`module-${module.title.toLowerCase().replaceAll(' ', '-')}`"
          @click="openModule(module)"
        >
          <img
            :src="module.image"
            alt=""
            aria-hidden="true"
            class="absolute inset-0 h-full w-full object-cover opacity-55 transition-transform duration-300 group-hover:scale-105"
            loading="lazy"
          />
          <div
            class="absolute inset-0 bg-gradient-to-t from-[#05070d] via-[#05070d]/80 to-[#05070d]/25"
            aria-hidden="true"
          />
          <div class="relative flex h-full flex-col justify-end p-4">
            <h3 class="font-semibold text-white">{{ module.title }}</h3>
            <p class="mt-1 text-xs text-white/80">{{ module.description }}</p>
          </div>
        </button>
      </div>
    </section>

    <div class="grid gap-4 lg:grid-cols-3">
      <Card class="game-texture">
        <CardHeader>
          <CardTitle>Runtime</CardTitle>
          <CardDescription>Reported by the running API, not assumed by the interface.</CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-2" data-testid="runtime-card">
          <template v-if="connection.system">
            <StatusIndicator
              :tone="connection.system.data_mode === 'grid_metadata' ? 'neutral' : 'warning'"
              :label="connection.system.data_mode === 'grid_metadata' ? 'Validated metadata' : 'Demonstration data'"
            />
            <StatusIndicator
              tone="neutral"
              :label="`Runtime AI: ${connection.system.runtime_ai.status}`"
              data-testid="runtime-ai-status"
            />
            <StatusIndicator
              v-if="activeMode === 'grid_metadata'"
              tone="neutral"
              label="Metadata mode: owner-attested validated export"
            />
            <StatusIndicator
              v-else
              tone="neutral"
              label="Synthetic fixtures: active"
            />
            <StatusIndicator tone="neutral" label="Real match feed: not connected" />
            <p class="text-xs text-text-secondary">Local application · data stays on this machine</p>
          </template>
          <ErrorState v-else-if="connection.state === 'offline'" title="The API is unreachable" />
          <LoadingState v-else label="Checking API" />
        </CardContent>
      </Card>

      <Card class="lg:col-span-2">
        <CardHeader>
          <CardTitle>Data readiness · {{ gameNames[ui.selectedGame] }}</CardTitle>
          <CardDescription>Available analyses and source coverage for the selected game.</CardDescription>
        </CardHeader>
        <CardContent>
          <LoadingState v-if="dataset.status.value === 'loading'" label="Loading dataset status" />
          <ErrorState v-else-if="dataset.status.value === 'error'" title="Dataset status unavailable" :error="dataset.error.value" :retry="dataset.reload" />
          <template v-else>
            <DataQualityIndicator v-for="item in dataset.data.value ?? []" :key="item.game" :dataset="item" />
          </template>
          <div class="mt-4">
            <h3 class="mb-2 text-sm font-medium">Available analyses</h3>
            <LoadingState v-if="metrics.status.value === 'loading'" label="Loading metrics" />
            <ErrorState v-else-if="metrics.status.value === 'error'" title="Metrics unavailable" :error="metrics.error.value" />
            <ul v-else class="flex flex-col gap-2" data-testid="metric-list">
              <li v-for="metric in metrics.data.value ?? []" :key="metric.metric_id" class="flex flex-wrap items-center gap-2 text-sm">
                <span class="flex items-center gap-2">
                  <img
                    v-if="metricIcons[metric.metric_id]"
                    :src="metricIcons[metric.metric_id]"
                    alt=""
                    aria-hidden="true"
                    class="size-5 object-contain"
                  />
                  {{ metric.name }}
                </span>
                <StatusIndicator
                  :tone="availabilityPresentation[availability(metric)]?.tone ?? 'neutral'"
                  :label="availabilityLabel(metric)"
                />
                <StatusIndicator
                  v-if="activeMode !== 'grid_metadata'"
                  :tone="availabilityPresentation[metric.availability.grid]?.tone ?? 'neutral'"
                  :label="`Real data: ${availabilityPresentation[metric.availability.grid]?.label ?? metric.availability.grid}`"
                />
              </li>
            </ul>
          </div>
        </CardContent>
      </Card>
    </div>
  </div>
</template>
