<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import {
  ApiError,
  type Drill,
  type DrillAttempt,
  type DrillReveal,
  type DrillSourceDetail,
  type DrillSourceOption,
  type DrillSummary,
  type PreparationSummary,
  type WorkspaceSummary,
} from '@/api/client'
import { useApi } from '@/api/inject'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import { emptyStateArt, workflowBadges } from '@/assets/interactive'
import AgentIdentity from '@/components/AgentIdentity.vue'
import ChampionIdentity from '@/components/ChampionIdentity.vue'
import PageHero from '@/components/hero/PageHero.vue'
import { formatTimestamp, gameNames } from '@/components/status'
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
const drills = ref<DrillSummary[]>([])
const selected = ref<Drill | null>(null)
const sources = ref<DrillSourceOption[]>([])
const sourceDetail = ref<DrillSourceDetail | null>(null)
const workspaces = ref<WorkspaceSummary[]>([])
const sessions = ref<PreparationSummary[]>([])
const attempt = ref<DrillAttempt | null>(null)
const reveal = ref<DrillReveal | null>(null)
const message = ref<string | null>(null)
const actionError = ref<ApiError | null>(null)
const linkWorkspaceId = ref('')
const linkSessionId = ref('')
const activeTab = ref<'practice' | 'edit'>('practice')

const form = reactive({
  title: '',
  game: 'lol' as 'lol' | 'valorant',
  source_type: 'manual' as 'match' | 'round' | 'draft_scenario' | 'manual',
  source_id: '',
  decision_index: 0,
  visible_context: '',
  decision_point: '',
  question: '',
  responses: [
    { response_id: 'response-1', label: 'Option A', text: '' },
    { response_id: 'response-2', label: 'Option B', text: '' },
  ],
  coach_feedback: '',
  discussion_notes: '',
  manual_events_text: '',
})

const responseForm = reactive({
  participant_name: '',
  selected_response_id: '',
  response_text: '',
})

const game = computed(() => ui.selectedGame)
const filteredSources = computed(() =>
  sources.value.filter((source) => source.source_type === form.source_type),
)
const manualEvents = computed(() =>
  form.manual_events_text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((label, index) => ({ sequence: index + 1, label, kind: 'coach_authored', team_id: null, source_ref: null })),
)
const previewEvents = computed(() => {
  if (sourceDetail.value) return sourceDetail.value.sequence.slice(0, form.decision_index)
  if (selected.value && form.source_type === 'manual') return selected.value.visible_events
  return manualEvents.value.slice(0, form.decision_index)
})
const canRecord = computed(() => selected.value !== null)
const canReveal = computed(() => selected.value?.reveal_available === true || attempt.value !== null)

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function resetForm(): void {
  form.title = ''
  form.game = game.value
  form.source_type = 'manual'
  form.source_id = ''
  form.decision_index = 0
  form.visible_context = ''
  form.decision_point = ''
  form.question = ''
  form.responses = [
    { response_id: 'response-1', label: 'Option A', text: '' },
    { response_id: 'response-2', label: 'Option B', text: '' },
  ]
  form.coach_feedback = ''
  form.discussion_notes = ''
  form.manual_events_text = ''
  sourceDetail.value = null
  attempt.value = null
  reveal.value = null
}

async function load(): Promise<void> {
  status.value = 'loading'
  loadError.value = null
  try {
    const [drillList, sourceList, workspacePage, sessionList] = await Promise.all([
      api.listDrills(game.value),
      api.listDrillSources(game.value),
      api.listWorkspaces({ game: game.value }),
      api.listPreparations(),
    ])
    drills.value = drillList.items
    sources.value = sourceList
    workspaces.value = workspacePage.items
    sessions.value = sessionList.items.filter((item) => item.game === game.value)
    const first = drills.value[0]
    if (first && selected.value === null) await openDrill(first.drill_id)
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

async function openDrill(drillId: string): Promise<void> {
  actionError.value = null
  message.value = null
  try {
    const drill = await api.getDrill(drillId)
    selected.value = drill
    activeTab.value = 'practice'
    attempt.value = null
    reveal.value = null
    form.title = drill.title
    form.game = drill.game
    form.source_type = drill.source_type
    form.source_id = drill.source_id
    form.decision_index = drill.decision_index
    form.visible_context = drill.visible_context
    form.decision_point = drill.decision_point
    form.question = drill.question
    form.responses = drill.responses.map((response) => ({ ...response }))
    form.coach_feedback = drill.coach_feedback
    form.discussion_notes = drill.discussion_notes
    form.manual_events_text = drill.visible_events.map((event) => event.label).join('\n')
    sourceDetail.value =
      drill.source_type === 'manual'
        ? null
        : await api.getDrillSource(drill.source_type, drill.source_id, drill.game)
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

function newDrill(): void {
  selected.value = null
  activeTab.value = 'edit'
  resetForm()
}

async function onSourceTypeChange(): Promise<void> {
  sourceDetail.value = null
  form.source_id = ''
  form.decision_index = 0
  if (form.source_type === 'manual') return
  const first = filteredSources.value[0]
  if (first) await selectSource(first.source_id)
}

async function selectSource(sourceId: string): Promise<void> {
  form.source_id = sourceId
  const option = filteredSources.value.find((item) => item.source_id === sourceId)
  if (!option) return
  const detail = await api.getDrillSource(option.source_type, option.source_id, option.game)
  sourceDetail.value = detail
  form.decision_index = Math.floor(detail.sequence.length / 2)
}

function addResponse(): void {
  if (form.responses.length >= 8) return
  const id = `response-${form.responses.length + 1}`
  form.responses.push({ response_id: id, label: `Option ${form.responses.length + 1}`, text: '' })
}

function removeResponse(index: number): void {
  if (form.responses.length <= 1) return
  form.responses.splice(index, 1)
}

async function saveDrill(): Promise<void> {
  actionError.value = null
  message.value = null
  try {
    const payload = {
      game: form.game,
      title: form.title.trim(),
      source_type: form.source_type,
      source_id: form.source_type === 'manual' ? null : form.source_id,
      manual_events: form.source_type === 'manual' ? manualEvents.value : [],
      decision_index: form.decision_index,
      visible_context: form.visible_context,
      decision_point: form.decision_point.trim(),
      question: form.question.trim(),
      responses: form.responses.filter((response) => response.text.trim() !== ''),
      coach_feedback: form.coach_feedback,
      discussion_notes: form.discussion_notes,
    }
    if (selected.value) {
      const updated = await api.updateDrill(selected.value.drill_id, {
        expected_revision: selected.value.revision,
        title: payload.title,
        decision_index: payload.decision_index,
        visible_context: payload.visible_context,
        decision_point: payload.decision_point,
        question: payload.question,
        responses: payload.responses,
        coach_feedback: payload.coach_feedback,
        discussion_notes: payload.discussion_notes,
      })
      selected.value = updated
      message.value = `Drill saved as revision ${updated.revision}.`
    } else {
      const created = await api.createDrill(payload)
      selected.value = created
      message.value = `Drill created as revision ${created.revision}.`
    }
    drills.value = (await api.listDrills(game.value)).items
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function recordAttempt(): Promise<void> {
  if (!selected.value) return
  actionError.value = null
  try {
    attempt.value = await api.recordDrillAttempt(selected.value.drill_id, {
      participant_name: responseForm.participant_name,
      selected_response_id: responseForm.selected_response_id || null,
      response_text: responseForm.response_text,
    })
    selected.value = await api.getDrill(selected.value.drill_id)
    message.value = 'Response recorded before reveal. The subsequent events remain hidden until reveal.'
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function revealDrill(): Promise<void> {
  if (!selected.value || !attempt.value) return
  actionError.value = null
  try {
    reveal.value = await api.revealDrill(selected.value.drill_id, attempt.value.attempt_id)
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function duplicateDrill(): Promise<void> {
  if (!selected.value) return
  actionError.value = null
  try {
    const copy = await api.duplicateDrill(selected.value.drill_id)
    drills.value = (await api.listDrills(game.value)).items
    await openDrill(copy.drill_id)
    message.value = 'Drill duplicated as a reusable copy.'
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function deleteDrill(): Promise<void> {
  if (!selected.value || !window.confirm('Delete this drill and its recorded attempts?')) return
  await api.deleteDrill(selected.value.drill_id)
  selected.value = null
  resetForm()
  drills.value = (await api.listDrills(game.value)).items
}

async function linkWorkspace(): Promise<void> {
  if (!selected.value || !linkWorkspaceId.value) return
  actionError.value = null
  try {
    selected.value = await api.linkDrillWorkspace(selected.value.drill_id, linkWorkspaceId.value)
    message.value = 'Workspace linked to the drill.'
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function unlinkWorkspace(linkId: string): Promise<void> {
  if (!selected.value) return
  selected.value = await api.unlinkDrillWorkspace(selected.value.drill_id, linkId)
}

async function linkSession(): Promise<void> {
  if (!selected.value || !linkSessionId.value) return
  actionError.value = null
  try {
    selected.value = await api.linkDrillPreparation(selected.value.drill_id, linkSessionId.value)
    message.value = 'Drill attached to match preparation.'
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function unlinkSession(sessionId: string): Promise<void> {
  if (!selected.value) return
  selected.value = await api.unlinkDrillPreparation(selected.value.drill_id, sessionId)
}
</script>

<template>
  <LoadingState v-if="status === 'loading'" label="Opening Decision Drills" />
  <ErrorState v-else-if="status === 'error'" title="Decision Drills could not be opened" :error="loadError" :retry="load" />
  <div v-else class="flex flex-col gap-6">
    <PageHero
      image="/assets/matchbraid/decision-drills.webp"
      position="center center"
      compact
      eyebrow="Decide · respond · reveal"
      title="Decision Drills"
      description="Coach-led decision review with server-enforced chronological visibility. Responses are recorded before reveal; no automatic grading or counterfactual inference."
    >
      <template #actions>
        <Button size="sm" data-testid="new-drill" @click="newDrill">New drill</Button>
      </template>
    </PageHero>

    <div class="grid gap-6 xl:grid-cols-[20rem_minmax(0,1fr)]">
      <Card>
        <CardHeader>
          <CardTitle>Drills</CardTitle>
          <CardDescription>{{ drills.length }} saved drills for {{ gameNames[game] ?? game }}</CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-2" data-testid="drill-list">
          <button
            v-for="drill in drills"
            :key="drill.drill_id"
            type="button"
            class="rounded-md border p-3 text-left text-sm"
            :class="selected?.drill_id === drill.drill_id ? 'border-brand bg-elevated' : ''"
            :data-testid="`drill-item-${drill.drill_id}`"
            @click="openDrill(drill.drill_id)"
          >
            <span class="block font-medium">{{ drill.title }}</span>
            <span class="block text-xs text-text-secondary">
              {{ drill.source_label }} · {{ drill.attempt_count }} attempts
            </span>
            <Badge class="mt-1" variant="outline">
              {{ drill.source_kind === 'recorded_synthetic' ? 'Recorded synthetic' : 'Coach-authored hypothetical' }}
            </Badge>
          </button>
          <p v-if="drills.length === 0" class="text-sm text-text-secondary">No drills yet.</p>
        </CardContent>
      </Card>

      <div class="flex flex-col gap-4">
        <div v-if="selected" role="tablist" aria-label="Drill mode" class="flex gap-2">
          <Button
            role="tab"
            size="sm"
            :variant="activeTab === 'practice' ? 'secondary' : 'ghost'"
            :aria-selected="activeTab === 'practice'"
            data-testid="drill-tab-practice"
            @click="activeTab = 'practice'"
          >
            Run drill
          </Button>
          <Button
            role="tab"
            size="sm"
            :variant="activeTab === 'edit' ? 'secondary' : 'ghost'"
            :aria-selected="activeTab === 'edit'"
            data-testid="drill-tab-edit"
            @click="activeTab = 'edit'"
          >
            Edit drill
          </Button>
        </div>

        <Card v-if="!selected || activeTab === 'edit'">
          <CardHeader>
            <CardTitle>{{ selected ? 'Edit drill' : 'New drill' }}</CardTitle>
            <CardDescription>
              Select a synthetic match, round, draft scenario, or author a situation. Future events stay hidden
              from the participant view until a response is recorded.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-4">
            <div class="grid gap-3 md:grid-cols-2">
              <div class="flex flex-col gap-1">
                <Label for="drill-title">Title</Label>
                <Input id="drill-title" v-model="form.title" maxlength="120" data-testid="drill-title" />
              </div>
              <div class="flex flex-col gap-1">
                <Label for="drill-game">Game</Label>
                <select
                  id="drill-game"
                  v-model="form.game"
                  class="h-9 rounded-md border bg-transparent px-2 text-sm"
                  :disabled="selected !== null"
                  data-testid="drill-game"
                >
                  <option value="lol">League of Legends</option>
                  <option value="valorant">VALORANT</option>
                </select>
              </div>
              <div class="flex flex-col gap-1">
                <Label for="drill-source-type">Source</Label>
                <select
                  id="drill-source-type"
                  v-model="form.source_type"
                  class="h-9 rounded-md border bg-transparent px-2 text-sm"
                  :disabled="selected !== null"
                  data-testid="drill-source-type"
                  @change="onSourceTypeChange"
                >
                  <option value="manual">Coach-authored situation</option>
                  <option value="match">Synthetic match</option>
                  <option value="round">Synthetic round</option>
                  <option value="draft_scenario">Fearless draft scenario</option>
                </select>
              </div>
              <div v-if="form.source_type !== 'manual'" class="flex flex-col gap-1">
                <Label for="drill-source">Available source</Label>
                <select
                  id="drill-source"
                  v-model="form.source_id"
                  class="h-9 rounded-md border bg-transparent px-2 text-sm"
                  :disabled="selected !== null"
                  data-testid="drill-source"
                  @change="selectSource(($event.target as HTMLSelectElement).value)"
                >
                  <option value="" disabled>Select a source</option>
                  <option
                    v-for="source in filteredSources"
                    :key="source.source_id"
                    :value="source.source_id"
                  >
                    {{ source.label }} · {{ source.event_count }} events
                  </option>
                </select>
              </div>
              <div class="flex flex-col gap-1">
                <Label for="drill-decision-index">Decision point (events visible)</Label>
                <Input
                  id="drill-decision-index"
                  v-model.number="form.decision_index"
                  type="number"
                  min="0"
                  :max="sourceDetail?.sequence.length ?? manualEvents.length"
                  data-testid="drill-decision-index"
                />
              </div>
            </div>
            <div v-if="form.source_type === 'manual'" class="flex flex-col gap-1">
              <Label for="drill-manual-events">Coach-authored sequence (one event per line)</Label>
              <Textarea
                id="drill-manual-events"
                v-model="form.manual_events_text"
                rows="5"
                maxlength="5000"
                placeholder="Opening setup\nOpponent shows utility\nDecision point"
                data-testid="drill-manual-events"
              />
            </div>
            <div class="flex flex-col gap-1">
              <Label for="drill-visible-context">Visible context</Label>
              <Textarea id="drill-visible-context" v-model="form.visible_context" maxlength="4000" data-testid="drill-visible-context" />
            </div>
            <div class="grid gap-3 md:grid-cols-2">
              <div class="flex flex-col gap-1">
                <Label for="drill-decision-point">Decision point</Label>
                <Textarea id="drill-decision-point" v-model="form.decision_point" maxlength="2000" data-testid="drill-decision-point" />
              </div>
              <div class="flex flex-col gap-1">
                <Label for="drill-question">Question</Label>
                <Textarea id="drill-question" v-model="form.question" maxlength="2000" data-testid="drill-question" />
              </div>
            </div>
            <fieldset class="flex flex-col gap-2 rounded-md border p-3">
              <legend class="px-1 text-sm font-medium">Possible responses</legend>
              <div
                v-for="(response, index) in form.responses"
                :key="response.response_id"
                class="flex flex-wrap items-end gap-2"
              >
                <Input v-model="response.label" maxlength="120" class="w-32" :aria-label="`Response ${index + 1} label`" />
                <Input v-model="response.text" maxlength="1000" class="min-w-56 flex-1" :aria-label="`Response ${index + 1} text`" />
                <Button variant="ghost" size="sm" :disabled="form.responses.length <= 1" @click="removeResponse(index)">
                  Remove
                </Button>
              </div>
              <Button variant="outline" size="sm" class="self-start" :disabled="form.responses.length >= 8" @click="addResponse">
                Add response
              </Button>
            </fieldset>
            <div class="grid gap-3 md:grid-cols-2">
              <div class="flex flex-col gap-1">
                <Label for="drill-feedback">Coach feedback (shown at reveal)</Label>
                <Textarea id="drill-feedback" v-model="form.coach_feedback" maxlength="4000" data-testid="drill-feedback" />
              </div>
              <div class="flex flex-col gap-1">
                <Label for="drill-notes">Discussion notes</Label>
                <Textarea id="drill-notes" v-model="form.discussion_notes" maxlength="4000" data-testid="drill-notes" />
              </div>
            </div>
            <div class="flex flex-wrap gap-2">
              <Button size="sm" data-testid="save-drill" @click="saveDrill">Save drill</Button>
              <Button v-if="selected" variant="outline" size="sm" data-testid="duplicate-drill" @click="duplicateDrill">
                Duplicate
              </Button>
              <Button v-if="selected" variant="ghost" size="sm" @click="deleteDrill">Delete</Button>
            </div>
            <p v-if="message" role="status" class="text-sm text-success" data-testid="drill-message">{{ message }}</p>
            <ErrorState v-if="actionError" title="The drill action failed" :error="actionError" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Exercise preview</CardTitle>
            <CardDescription>
              Participant view: only the events at or before the decision index are visible. The full source is
              available to the coach for choosing the decision point.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-3" data-testid="drill-preview">
            <p class="text-sm">{{ form.visible_context || 'No additional visible context.' }}</p>
            <p class="font-medium">{{ form.decision_point || 'No decision point written.' }}</p>
            <p class="text-sm">{{ form.question || 'No question written.' }}</p>
            <ol class="flex flex-col gap-1 text-sm">
              <li v-for="event in previewEvents" :key="event.sequence" class="rounded border p-2">
                <span class="font-mono text-xs">{{ event.sequence }}.</span> {{ event.label }}
              </li>
            </ol>
            <p v-if="previewEvents.length === 0" class="text-sm text-text-secondary">
              No events are visible before the decision point.
            </p>
            <ul class="list-disc pl-5 text-sm">
              <li v-for="response in form.responses" :key="response.response_id">
                <strong>{{ response.label }}:</strong> {{ response.text }}
              </li>
            </ul>
          </CardContent>
        </Card>

        <Card v-if="selected">
          <CardHeader>
            <CardTitle>Response and reveal</CardTitle>
            <CardDescription>
              Record a participant response first. Reveal then shows subsequent recorded synthetic events or
              labels the coach-authored sequence as hypothetical; no grading is performed.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-3" data-testid="drill-response">
            <div class="grid gap-3 md:grid-cols-2">
              <div class="flex flex-col gap-1">
                <Label for="participant-name">Participant (optional)</Label>
                <Input id="participant-name" v-model="responseForm.participant_name" maxlength="120" data-testid="participant-name" />
              </div>
              <div class="flex flex-col gap-1">
                <Label for="participant-response">Selected response</Label>
                <select
                  id="participant-response"
                  v-model="responseForm.selected_response_id"
                  class="h-9 rounded-md border bg-transparent px-2 text-sm"
                  data-testid="participant-response"
                >
                  <option value="">Free text</option>
                  <option v-for="response in selected.responses" :key="response.response_id" :value="response.response_id">
                    {{ response.label }}
                  </option>
                </select>
              </div>
            </div>
            <Textarea
              v-model="responseForm.response_text"
              rows="3"
              maxlength="4000"
              placeholder="Response or free-text reasoning"
              data-testid="participant-response-text"
            />
            <EmptyState
              v-if="!attempt && !reveal"
              title="No response recorded yet"
              description="Record a participant response before revealing subsequent events."
              :image="emptyStateArt.drillResponses"
            />
            <div class="flex flex-wrap gap-2">
              <Button size="sm" :disabled="!canRecord" data-testid="record-response" @click="recordAttempt">
                Record response
              </Button>
              <Button
                variant="outline"
                size="sm"
                :disabled="!canReveal"
                data-testid="reveal-drill"
                @click="revealDrill"
              >
                Reveal subsequent events
              </Button>
            </div>
            <p v-if="attempt" class="flex items-center gap-2 text-sm text-success" data-testid="attempt-recorded">
              <img :src="workflowBadges.reviewed" alt="" aria-hidden="true" class="size-6 object-contain" />
              Response recorded at {{ formatTimestamp(attempt.created_at) }}.
            </p>
            <div v-if="reveal" class="flex flex-col gap-2 rounded-md border p-3" data-testid="drill-reveal">
              <p class="font-medium">{{ reveal.reveal_label }}</p>
              <ol class="flex flex-col gap-1 text-sm">
                <li
                  v-for="event in reveal.sequence"
                  :key="event.sequence"
                  class="rounded border p-2"
                  :class="event.sequence > selected.decision_index ? 'border-brand bg-elevated' : ''"
                >
                  <span class="flex flex-wrap items-center gap-2">
                    <ChampionIdentity
                      v-if="event.champion_id"
                      :champion-id="event.champion_id"
                      :name="event.label"
                    />
                    <AgentIdentity
                      v-else-if="event.agent_id"
                      :agent-id="event.agent_id"
                      :name="event.label"
                    />
                    <span><span class="font-mono text-xs">{{ event.sequence }}.</span> {{ event.label }}</span>
                  </span>
                  <Badge v-if="event.sequence > selected.decision_index" class="ml-1" variant="outline">
                    revealed
                  </Badge>
                </li>
              </ol>
              <section v-if="reveal.coach_feedback">
                <h4 class="text-sm font-medium">Coach feedback</h4>
                <p class="whitespace-pre-wrap text-sm">{{ reveal.coach_feedback }}</p>
              </section>
              <section v-if="reveal.discussion_notes">
                <h4 class="text-sm font-medium">Discussion notes</h4>
                <p class="whitespace-pre-wrap text-sm">{{ reveal.discussion_notes }}</p>
              </section>
            </div>
          </CardContent>
        </Card>

        <Card v-if="selected">
          <CardHeader>
            <CardTitle>Links</CardTitle>
            <CardDescription>Attach this drill to workspaces and match preparation sessions.</CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-3">
            <div class="flex flex-wrap items-end gap-2">
              <select v-model="linkWorkspaceId" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
                <option value="">Select workspace</option>
                <option v-for="workspace in workspaces" :key="workspace.id" :value="workspace.id">
                  {{ workspace.title }}
                </option>
              </select>
              <Button variant="outline" size="sm" @click="linkWorkspace">Link workspace</Button>
            </div>
            <ul class="flex flex-col gap-1 text-sm">
              <li v-for="link in selected.workspace_links" :key="link.link_id" class="flex items-center gap-2">
                <RouterLink
                  :to="{ name: 'workspace', params: { id: link.workspace_id } }"
                  class="font-medium hover:underline"
                >
                  {{ link.title }}
                </RouterLink>
                <span class="text-xs text-text-secondary">· revision {{ link.revision }}</span>
                <Badge v-if="link.stale" variant="outline">stale</Badge>
                <Button variant="ghost" size="sm" @click="unlinkWorkspace(link.link_id)">Remove</Button>
              </li>
            </ul>
            <div class="flex flex-wrap items-end gap-2">
              <select v-model="linkSessionId" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
                <option value="">Select preparation</option>
                <option v-for="session in sessions" :key="session.session_id" :value="session.session_id">
                  {{ session.title }}
                </option>
              </select>
              <Button variant="outline" size="sm" @click="linkSession">Attach to preparation</Button>
            </div>
            <ul class="flex flex-col gap-1 text-sm">
              <li v-for="sessionId in selected.preparation_ids" :key="sessionId" class="flex items-center gap-2">
                <RouterLink
                  :to="{ name: 'preparation', params: { id: sessionId } }"
                  class="font-medium hover:underline"
                >
                  {{ sessions.find((item) => item.session_id === sessionId)?.title ?? sessionId }}
                </RouterLink>
                <Button variant="ghost" size="sm" @click="unlinkSession(sessionId)">Remove</Button>
              </li>
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  </div>
</template>
