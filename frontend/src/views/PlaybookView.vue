<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import {
  ApiError,
  type DrillSummary,
  type MapAnnotation,
  type PreparationSession,
  type PreparationSummary,
  type Strategy,
  type StrategySummary,
  type WorkspaceSummary,
} from '@/api/client'
import { useApi } from '@/api/inject'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import { emptyStateArt, workflowBadges } from '@/assets/interactive'
import PageHero from '@/components/hero/PageHero.vue'
import StrategyMapAnnotations from '@/components/playbook/StrategyMapAnnotations.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { useUiStore } from '@/stores/ui'

const api = useApi()
const ui = useUiStore()

const status = ref<'loading' | 'ready' | 'error'>('loading')
const loadError = ref<ApiError | null>(null)
const strategies = ref<StrategySummary[]>([])
const selected = ref<Strategy | null>(null)
const workspaces = ref<WorkspaceSummary[]>([])
const drills = ref<DrillSummary[]>([])
const sessions = ref<PreparationSummary[]>([])
const sessionFindings = ref<PreparationSession | null>(null)
const message = ref<string | null>(null)
const actionError = ref<ApiError | null>(null)

const filters = reactive({ query: '', tag: '', category: '', archived: false })
const linkForm = reactive({ workspace_id: '', scenario_id: '', session_id: '', finding_id: '', drill_id: '' })
let localCounter = 0

const form = reactive({
  title: '',
  game: 'lol' as 'lol' | 'valorant',
  category: 'General',
  description: '',
  tags: '',
  objectives: '',
  execution_notes: '',
  alternatives: [] as { alternative_id: string; strategy_id: string | null; title: string; description: string }[],
  map_annotations: [] as MapAnnotation[],
})

const game = computed(() => ui.selectedGame)

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function localId(prefix: string): string {
  localCounter += 1
  return `${prefix}-${Date.now().toString(36)}-${localCounter}`
}

function resetForm(): void {
  form.title = ''
  form.game = game.value
  form.category = 'General'
  form.description = ''
  form.tags = ''
  form.objectives = ''
  form.execution_notes = ''
  form.alternatives = []
  form.map_annotations = []
}

async function load(): Promise<void> {
  status.value = 'loading'
  loadError.value = null
  try {
    const [strategyList, workspacePage, drillList, sessionList] = await Promise.all([
      api.listStrategies({ game: game.value, query: filters.query || undefined, tag: filters.tag || undefined, category: filters.category || undefined, archived: filters.archived }),
      api.listWorkspaces({ game: game.value }),
      api.listDrills(game.value),
      api.listPreparations(),
    ])
    strategies.value = strategyList.items
    workspaces.value = workspacePage.items
    drills.value = drillList.items
    sessions.value = sessionList.items.filter((item) => item.game === game.value)
    const first = strategies.value[0]
    if (first && selected.value === null) await openStrategy(first.strategy_id)
    status.value = 'ready'
  } catch (caught) {
    loadError.value = asError(caught)
    status.value = 'error'
  }
}

watch(
  game,
  () => {
    selected.value = null
    void load()
  },
  { immediate: true },
)

async function openStrategy(strategyId: string): Promise<void> {
  actionError.value = null
  message.value = null
  try {
    const strategy = await api.getStrategy(strategyId)
    selected.value = strategy
    form.title = strategy.title
    form.game = strategy.game
    form.category = strategy.category
    form.description = strategy.description
    form.tags = strategy.tags.join(', ')
    form.objectives = strategy.objectives.join('\n')
    form.execution_notes = strategy.execution_notes
    form.alternatives = strategy.alternatives.map((alternative) => ({
      ...alternative,
      strategy_id: alternative.strategy_id ?? null,
    }))
    form.map_annotations = strategy.map_annotations.map((annotation) => ({ ...annotation }))
    sessionFindings.value = null
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

function newStrategy(): void {
  selected.value = null
  sessionFindings.value = null
  resetForm()
}

function addAlternative(): void {
  form.alternatives.push({
    alternative_id: localId('alternative'),
    strategy_id: null,
    title: '',
    description: '',
  })
}

function removeAlternative(index: number): void {
  form.alternatives.splice(index, 1)
}

async function saveStrategy(): Promise<void> {
  actionError.value = null
  message.value = null
  const payload = {
    game: form.game,
    title: form.title.trim(),
    category: form.category.trim(),
    description: form.description,
    tags: form.tags.split(',').map((tag) => tag.trim()).filter(Boolean),
    objectives: form.objectives.split('\n').map((item) => item.trim()).filter(Boolean),
    execution_notes: form.execution_notes,
    alternatives: form.alternatives.filter((item) => item.title.trim() !== ''),
    map_annotations: form.map_annotations,
  }
  try {
    if (selected.value) {
      const updated = await api.updateStrategy(selected.value.strategy_id, {
        expected_revision: selected.value.revision,
        ...payload,
      })
      selected.value = updated
      message.value = `Strategy saved as revision ${updated.revision}.`
    } else {
      const created = await api.createStrategy(payload)
      selected.value = created
      message.value = `Strategy created as revision ${created.revision}.`
    }
    strategies.value = (await api.listStrategies({ game: game.value, archived: filters.archived })).items
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function duplicateStrategy(): Promise<void> {
  if (!selected.value) return
  const copy = await api.duplicateStrategy(selected.value.strategy_id)
  strategies.value = (await api.listStrategies({ game: game.value, archived: filters.archived })).items
  await openStrategy(copy.strategy_id)
  message.value = 'Strategy duplicated as a reusable copy.'
}

async function archiveStrategy(): Promise<void> {
  if (!selected.value) return
  const updated = await api.archiveStrategy(
    selected.value.strategy_id,
    selected.value.revision,
    !selected.value.archived,
  )
  selected.value = updated
  strategies.value = (await api.listStrategies({ game: game.value, archived: filters.archived })).items
  message.value = updated.archived ? 'Strategy archived.' : 'Strategy restored.'
}

async function linkWorkspace(): Promise<void> {
  if (!selected.value || !linkForm.workspace_id) return
  actionError.value = null
  try {
    selected.value = await api.linkStrategyWorkspace(
      selected.value.strategy_id,
      linkForm.workspace_id,
      linkForm.scenario_id.trim() || null,
    )
    message.value = 'Workspace linked.'
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function unlinkWorkspace(linkId: string): Promise<void> {
  if (!selected.value) return
  selected.value = await api.unlinkStrategyWorkspace(selected.value.strategy_id, linkId)
}

async function loadFindings(sessionId: string): Promise<void> {
  linkForm.session_id = sessionId
  sessionFindings.value = sessionId ? await api.getPreparation(sessionId) : null
  linkForm.finding_id = sessionFindings.value?.findings[0]?.finding_id ?? ''
}

async function linkFinding(): Promise<void> {
  if (!selected.value || !linkForm.session_id || !linkForm.finding_id) return
  actionError.value = null
  try {
    selected.value = await api.linkStrategyFinding(
      selected.value.strategy_id,
      linkForm.session_id,
      linkForm.finding_id,
    )
    message.value = 'Saved finding linked with its evidence snapshot and classification.'
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function unlinkFinding(findingId: string): Promise<void> {
  if (!selected.value) return
  selected.value = await api.unlinkStrategyFinding(selected.value.strategy_id, findingId)
}

async function linkDrill(): Promise<void> {
  if (!selected.value || !linkForm.drill_id) return
  selected.value = await api.linkStrategyDrill(selected.value.strategy_id, linkForm.drill_id)
  message.value = 'Drill linked.'
}

async function unlinkDrill(drillId: string): Promise<void> {
  if (!selected.value) return
  selected.value = await api.unlinkStrategyDrill(selected.value.strategy_id, drillId)
}

async function attachPreparation(): Promise<void> {
  if (!selected.value || !linkForm.session_id) return
  selected.value = await api.linkStrategyPreparation(selected.value.strategy_id, linkForm.session_id)
  message.value = 'Strategy attached to match preparation.'
}

async function detachPreparation(sessionId: string): Promise<void> {
  if (!selected.value) return
  selected.value = await api.unlinkStrategyPreparation(selected.value.strategy_id, sessionId)
}
</script>

<template>
  <LoadingState v-if="status === 'loading'" label="Opening Strategy Playbook" />
  <ErrorState v-else-if="status === 'error'" title="The Strategy Playbook could not be opened" :error="loadError" :retry="load" />
  <div v-else class="flex flex-col gap-6">
    <PageHero
      image="/assets/matchbraid/strategy-playbook.webp"
      position="center center"
      compact
      eyebrow="Reusable coaching knowledge"
      title="Strategy Playbook"
      description="Persistent, searchable coach-authored strategies with workspaces, evidence snapshots, drills, and spatial annotations."
    >
      <template #actions>
        <Button size="sm" data-testid="new-strategy" @click="newStrategy">New strategy</Button>
      </template>
    </PageHero>

    <Card>
      <CardContent class="flex flex-wrap items-end gap-2 pt-6">
        <Input v-model="filters.query" placeholder="Search title, notes, tags" class="min-w-56 flex-1" aria-label="Search strategies" data-testid="strategy-search" />
        <Input v-model="filters.category" placeholder="Category" class="w-40" aria-label="Filter category" />
        <Input v-model="filters.tag" placeholder="Tag" class="w-36" aria-label="Filter tag" />
        <label class="flex items-center gap-2 text-sm">
          <input v-model="filters.archived" type="checkbox" /> Archived
        </label>
        <Button variant="outline" size="sm" data-testid="strategy-search-apply" @click="load">Search</Button>
      </CardContent>
    </Card>

    <div class="grid gap-6 xl:grid-cols-[20rem_minmax(0,1fr)]">
      <Card>
        <CardHeader>
          <CardTitle>Strategies</CardTitle>
          <CardDescription>{{ strategies.length }} matching strategies</CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-2" data-testid="strategy-list">
          <button
            v-for="strategy in strategies"
            :key="strategy.strategy_id"
            type="button"
            class="rounded-md border p-3 text-left text-sm"
            :class="selected?.strategy_id === strategy.strategy_id ? 'border-brand bg-elevated' : ''"
            :data-testid="`strategy-item-${strategy.strategy_id}`"
            @click="openStrategy(strategy.strategy_id)"
          >
            <span class="block font-medium">{{ strategy.title }}</span>
            <span class="block text-xs text-text-secondary">{{ strategy.category }} · {{ strategy.tags.join(', ') }}</span>
            <Badge v-if="strategy.archived" class="mt-1" variant="outline">archived</Badge>
          </button>
          <EmptyState
            v-if="strategies.length === 0"
            title="No strategies yet"
            description="Create a reusable strategy to link evidence, drills, and preparation."
            :image="emptyStateArt.strategies"
          />
        </CardContent>
      </Card>

      <div class="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle>{{ selected ? 'Edit strategy' : 'New strategy' }}</CardTitle>
            <CardDescription>
              Strategies are coach-authored. Evidence snapshots and source versions are preserved when linked.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-4">
            <div class="grid gap-3 md:grid-cols-2">
              <div class="flex flex-col gap-1">
                <Label for="strategy-title">Title</Label>
                <Input id="strategy-title" v-model="form.title" maxlength="120" data-testid="strategy-title" />
              </div>
              <div class="flex flex-col gap-1">
                <Label for="strategy-category">Category</Label>
                <Input id="strategy-category" v-model="form.category" maxlength="80" data-testid="strategy-category" />
              </div>
              <div class="flex flex-col gap-1">
                <Label for="strategy-game">Game</Label>
                <select
                  id="strategy-game"
                  v-model="form.game"
                  class="h-9 rounded-md border bg-transparent px-2 text-sm"
                  :disabled="selected !== null"
                  data-testid="strategy-game"
                >
                  <option value="lol">League of Legends</option>
                  <option value="valorant">VALORANT</option>
                </select>
              </div>
              <div class="flex flex-col gap-1">
                <Label for="strategy-tags">Tags (comma separated)</Label>
                <Input id="strategy-tags" v-model="form.tags" maxlength="400" data-testid="strategy-tags" />
              </div>
            </div>
            <div class="flex flex-col gap-1">
              <Label for="strategy-description">Description</Label>
              <Textarea id="strategy-description" v-model="form.description" maxlength="4000" data-testid="strategy-description" />
            </div>
            <div class="grid gap-3 md:grid-cols-2">
              <div class="flex flex-col gap-1">
                <Label for="strategy-objectives">Coaching objectives (one per line)</Label>
                <Textarea id="strategy-objectives" v-model="form.objectives" rows="4" data-testid="strategy-objectives" />
              </div>
              <div class="flex flex-col gap-1">
                <Label for="strategy-execution">Execution notes</Label>
                <Textarea id="strategy-execution" v-model="form.execution_notes" rows="4" maxlength="8000" data-testid="strategy-execution" />
              </div>
            </div>
            <fieldset class="flex flex-col gap-2 rounded-md border p-3">
              <legend class="px-1 text-sm font-medium">Alternative strategies</legend>
              <div v-for="(alternative, index) in form.alternatives" :key="alternative.alternative_id" class="flex flex-wrap items-end gap-2">
                <Input v-model="alternative.title" placeholder="Alternative title" maxlength="120" class="w-48" />
                <Input v-model="alternative.description" placeholder="When to use it" maxlength="2000" class="min-w-56 flex-1" />
                <Button variant="ghost" size="sm" @click="removeAlternative(index)">Remove</Button>
              </div>
              <Button variant="outline" size="sm" class="self-start" @click="addAlternative">Add alternative</Button>
            </fieldset>
            <fieldset class="flex flex-col gap-2 rounded-md border p-3">
              <legend class="px-1 text-sm font-medium">Coach-authored map annotations</legend>
              <StrategyMapAnnotations v-model="form.map_annotations" :game="form.game" />
            </fieldset>
            <div class="flex flex-wrap gap-2">
              <Button size="sm" data-testid="save-strategy" @click="saveStrategy">Save strategy</Button>
              <Button v-if="selected" variant="outline" size="sm" data-testid="duplicate-strategy" @click="duplicateStrategy">
                Duplicate
              </Button>
              <Button v-if="selected" variant="outline" size="sm" data-testid="archive-strategy" @click="archiveStrategy">
                {{ selected.archived ? 'Restore' : 'Archive' }}
              </Button>
            </div>
            <p v-if="message" role="status" class="text-sm text-success" data-testid="strategy-message">{{ message }}</p>
            <ErrorState v-if="actionError" title="The strategy action failed" :error="actionError" />
          </CardContent>
        </Card>

        <Card v-if="selected">
          <CardHeader>
            <CardTitle>Links and provenance</CardTitle>
            <CardDescription>
              Link analytical workspaces, Fearless scenarios, saved evidence snapshots, drills, and preparation.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-4">
            <div class="flex flex-wrap items-end gap-2">
              <select v-model="linkForm.workspace_id" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
                <option value="">Select workspace</option>
                <option v-for="workspace in workspaces" :key="workspace.id" :value="workspace.id">
                  {{ workspace.title }}
                </option>
              </select>
              <Input v-model="linkForm.scenario_id" placeholder="Optional scenario ID" class="w-48" />
              <Button variant="outline" size="sm" @click="linkWorkspace">Link workspace</Button>
            </div>
            <ul class="flex flex-col gap-1 text-sm">
              <li v-for="link in selected.workspace_links" :key="link.link_id" class="flex flex-wrap items-center gap-2">
                <RouterLink
                  :to="{ name: 'workspace', params: { id: link.workspace_id } }"
                  class="font-medium hover:underline"
                >
                  {{ link.title }}
                </RouterLink>
                <span class="text-xs text-text-secondary">· revision {{ link.revision }}</span>
                <Badge v-if="link.scenario_id" variant="outline">scenario {{ link.scenario_id }}</Badge>
                <Badge v-if="link.stale" variant="outline">stale</Badge>
                <Button variant="ghost" size="sm" @click="unlinkWorkspace(link.link_id)">Remove</Button>
              </li>
            </ul>

            <div class="flex flex-wrap items-end gap-2">
              <select
                class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm"
                :value="linkForm.session_id"
                @change="loadFindings(($event.target as HTMLSelectElement).value)"
              >
                <option value="">Select preparation for finding</option>
                <option v-for="session in sessions" :key="session.session_id" :value="session.session_id">
                  {{ session.title }}
                </option>
              </select>
              <select v-model="linkForm.finding_id" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
                <option value="">Select saved finding</option>
                <option
                  v-for="finding in sessionFindings?.findings ?? []"
                  :key="finding.finding_id"
                  :value="finding.finding_id"
                >
                  {{ finding.title }} · {{ finding.classification }}
                </option>
              </select>
              <Button variant="outline" size="sm" @click="linkFinding">Link finding</Button>
            </div>
            <p v-if="selected.finding_links.length" class="flex items-center gap-2 text-xs text-success">
              <img :src="workflowBadges.linked" alt="" aria-hidden="true" class="size-5 object-contain" />
              Evidence snapshots linked
            </p>
            <ul class="flex flex-col gap-1 text-sm">
              <li v-for="link in selected.finding_links" :key="link.finding_id" class="flex flex-wrap items-center gap-2">
                <span>{{ link.title }}</span>
                <Badge variant="outline">{{ link.classification }}</Badge>
                <span class="font-mono text-xs">{{ link.snapshot_digest }}</span>
                <Button variant="ghost" size="sm" @click="unlinkFinding(link.finding_id)">Remove</Button>
              </li>
            </ul>

            <div class="flex flex-wrap items-end gap-2">
              <select v-model="linkForm.drill_id" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
                <option value="">Select drill</option>
                <option v-for="drill in drills" :key="drill.drill_id" :value="drill.drill_id">
                  {{ drill.title }}
                </option>
              </select>
              <Button variant="outline" size="sm" @click="linkDrill">Link drill</Button>
            </div>
            <ul class="flex flex-col gap-1 text-sm">
              <li v-for="link in selected.drill_links" :key="link.drill_id" class="flex items-center gap-2">
                <RouterLink :to="{ name: 'drills' }" class="font-medium hover:underline">{{ link.title }}</RouterLink>
                <Badge variant="outline">
                  {{ link.source_kind === 'recorded_synthetic' ? 'Recorded synthetic' : 'Coach-authored' }}
                </Badge>
                <Button variant="ghost" size="sm" @click="unlinkDrill(link.drill_id)">Remove</Button>
              </li>
            </ul>

            <div class="flex flex-wrap items-end gap-2">
              <select v-model="linkForm.session_id" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
                <option value="">Select preparation</option>
                <option v-for="session in sessions" :key="session.session_id" :value="session.session_id">
                  {{ session.title }}
                </option>
              </select>
              <Button variant="outline" size="sm" @click="attachPreparation">Attach to preparation</Button>
            </div>
            <ul class="flex flex-col gap-1 text-sm">
              <li v-for="sessionId in selected.preparation_ids" :key="sessionId" class="flex items-center gap-2">
                <RouterLink
                  :to="{ name: 'preparation', params: { id: sessionId } }"
                  class="font-medium hover:underline"
                >
                  {{ sessions.find((item) => item.session_id === sessionId)?.title ?? sessionId }}
                </RouterLink>
                <Button variant="ghost" size="sm" @click="detachPreparation(sessionId)">Remove</Button>
              </li>
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  </div>
</template>
