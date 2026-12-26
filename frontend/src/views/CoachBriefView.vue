<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import {
  ApiError,
  type BriefSection,
  type CoachBrief,
  type PreparationSession,
} from '@/api/client'
import { useApi } from '@/api/inject'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import PageHero from '@/components/hero/PageHero.vue'
import { gameNames } from '@/components/status'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import FindingGroups from '@/components/findings/FindingGroups.vue'
import { usePreparationStore } from '@/stores/preparation'

const props = withDefaults(defineProps<{ id: string; readOnly?: boolean }>(), { readOnly: false })
const api = useApi()
const store = usePreparationStore()

const status = ref<'loading' | 'ready' | 'error'>('loading')
const loadError = ref<ApiError | null>(null)
const session = ref<PreparationSession | null>(null)
const draft = ref<CoachBrief | null>(null)
const saving = ref(false)
const saveError = ref<ApiError | null>(null)
const savedMessage = ref<string | null>(null)

const newObservation = ref('')
const newDiscussion = ref('')
const newChecklist = ref('')
const newQuestion = ref('')
let localCounter = 0

const sectionLabels: Record<BriefSection, string> = {
  context: 'Match context',
  findings: 'Saved findings',
  comparisons: 'Scenario comparisons',
  observations: 'Observations & discussion',
  plans: 'Tactical plans',
  checklist: 'Checklist',
  questions: 'Outstanding questions',
}

function emptyBrief(): CoachBrief {
  return {
    title: 'Coach Brief',
    summary: '',
    opponent_tendencies: '',
    risks: '',
    tactical_plans: '',
    training_priorities: '',
    strategy_notes: '',
    drill_notes: '',
    observations: [],
    discussion_points: [],
    checklist: [],
    outstanding_questions: [],
    section_order: ['context', 'findings', 'comparisons', 'observations', 'plans', 'checklist', 'questions'],
  }
}

function cloneBrief(value: CoachBrief): CoachBrief {
  return JSON.parse(JSON.stringify(value)) as CoachBrief
}

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function localId(prefix: string): string {
  localCounter += 1
  return `${prefix}-${Date.now().toString(36)}-${localCounter}`
}

const brief = computed(() => draft.value ?? emptyBrief())
const analyticalFindings = computed(
  () => session.value?.findings.filter((finding) => finding.kind === 'analytical') ?? [],
)
const comparisonFindings = computed(
  () => session.value?.findings.filter((finding) => finding.kind === 'scenario_comparison') ?? [],
)
const isConflict = computed(() => saveError.value?.code === 'REVISION_CONFLICT')

async function load(): Promise<void> {
  status.value = 'loading'
  loadError.value = null
  saveError.value = null
  savedMessage.value = null
  try {
    const opened = await api.getPreparationBrief(props.id)
    session.value = opened
    store.current = opened
    draft.value = cloneBrief(opened.brief ?? emptyBrief())
    status.value = 'ready'
  } catch (caught) {
    loadError.value = asError(caught)
    status.value = 'error'
  }
}

watch(() => props.id, load, { immediate: true })

async function saveBrief(): Promise<void> {
  const current = session.value
  const value = draft.value
  if (!current || !value) return
  saving.value = true
  saveError.value = null
  savedMessage.value = null
  try {
    const saved = await store.saveBrief(api, current.session_id, {
      expected_revision: current.revision,
      brief: cloneBrief(value),
    })
    session.value = saved
    draft.value = cloneBrief(saved.brief ?? emptyBrief())
    savedMessage.value = `Coach Brief saved as revision ${saved.revision}.`
  } catch (caught) {
    saveError.value = asError(caught)
  } finally {
    saving.value = false
  }
}

function moveSection(index: number, delta: number): void {
  const value = draft.value
  if (!value) return
  const target = index + delta
  if (target < 0 || target >= value.section_order.length) return
  const order = [...value.section_order]
  const [moved] = order.splice(index, 1)
  order.splice(target, 0, moved!)
  value.section_order = order
  savedMessage.value = null
}

function addObservation(): void {
  const text = newObservation.value.trim()
  if (!text || !draft.value) return
  draft.value.observations.push({
    observation_id: localId('observation'),
    text,
    created_at: new Date().toISOString(),
  })
  newObservation.value = ''
  savedMessage.value = null
}

function removeObservation(id: string): void {
  if (!draft.value) return
  draft.value.observations = draft.value.observations.filter((item) => item.observation_id !== id)
}

function addDiscussion(): void {
  const text = newDiscussion.value.trim()
  if (!text || !draft.value) return
  draft.value.discussion_points.push(text)
  newDiscussion.value = ''
  savedMessage.value = null
}

function removeDiscussion(index: number): void {
  draft.value?.discussion_points.splice(index, 1)
}

function addChecklist(): void {
  const text = newChecklist.value.trim()
  if (!text || !draft.value) return
  draft.value.checklist.push({ item_id: localId('check'), label: text, done: false })
  newChecklist.value = ''
  savedMessage.value = null
}

function removeChecklist(id: string): void {
  if (!draft.value) return
  draft.value.checklist = draft.value.checklist.filter((item) => item.item_id !== id)
}

function addQuestion(): void {
  const text = newQuestion.value.trim()
  if (!text || !draft.value) return
  draft.value.outstanding_questions.push({
    question_id: localId('question'),
    text,
    resolved: false,
  })
  newQuestion.value = ''
  savedMessage.value = null
}

function removeQuestion(id: string): void {
  if (!draft.value) return
  draft.value.outstanding_questions = draft.value.outstanding_questions.filter(
    (item) => item.question_id !== id,
  )
}

function printBrief(): void {
  window.print()
}
</script>

<template>
  <LoadingState v-if="status === 'loading'" label="Opening Coach Brief" />
  <ErrorState
    v-else-if="status === 'error'"
    title="The Coach Brief could not be opened"
    :error="loadError"
    :retry="load"
  />
  <article v-else-if="session && draft && readOnly" class="print-brief mx-auto flex max-w-5xl flex-col gap-5" data-testid="brief-presentation">
    <header class="flex flex-wrap items-start justify-between gap-4 border-b pb-4">
      <div>
        <p class="text-sm text-text-secondary">Match preparation · Coach Brief</p>
        <h1 class="text-2xl font-semibold tracking-tight">{{ brief.title }}</h1>
        <p class="mt-1 text-sm text-text-secondary">
          {{ session.our_team }} vs {{ session.opponent }} · {{ session.planned_match_date }} · Bo{{ session.best_of }}
        </p>
      </div>
      <div class="flex flex-wrap gap-2 print:hidden">
        <RouterLink :to="{ name: 'preparation-brief', params: { id: session.session_id } }" :class="buttonVariants({ variant: 'outline', size: 'sm' })">
          Edit brief
        </RouterLink>
        <Button size="sm" data-testid="print-brief" @click="printBrief">Print</Button>
      </div>
    </header>

    <section
      v-for="section in brief.section_order"
      :key="section"
      class="print-card flex flex-col gap-3 rounded-lg border p-4"
      :data-testid="`present-section-${section}`"
    >
      <template v-if="section === 'context'">
        <h2 class="text-lg font-semibold">Match context</h2>
        <p v-if="brief.summary" class="whitespace-pre-wrap text-sm">{{ brief.summary }}</p>
        <dl class="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
          <dt class="text-text-secondary">Game</dt>
          <dd>{{ gameNames[session.game] ?? session.game }}</dd>
          <dt class="text-text-secondary">Teams</dt>
          <dd>{{ session.our_team }} vs {{ session.opponent }}</dd>
          <dt class="text-text-secondary">Planned match</dt>
          <dd>{{ session.planned_match_date }} · best of {{ session.best_of }}</dd>
          <dt class="text-text-secondary">Historical period</dt>
          <dd>{{ session.historical_period }}</dd>
          <dt class="text-text-secondary">Tournament context</dt>
          <dd>{{ session.tournament_context }}</dd>
          <dt class="text-text-secondary">Status</dt>
          <dd>{{ session.status }} · revision {{ session.revision }}</dd>
        </dl>
        <div v-if="session.objectives.length">
          <h3 class="text-sm font-medium">Objectives</h3>
          <ul class="list-disc pl-5 text-sm">
            <li v-for="objective in session.objectives" :key="objective">{{ objective }}</li>
          </ul>
        </div>
        <p v-if="session.coach_notes" class="whitespace-pre-wrap text-sm">
          <span class="font-medium">Coach notes:</span> {{ session.coach_notes }}
        </p>
        <div>
          <h3 class="text-sm font-medium">Linked workspaces</h3>
          <p v-if="session.workspace_links.length === 0" class="text-sm text-text-secondary">No linked workspaces.</p>
          <ul v-else class="flex flex-col gap-1 text-sm">
            <li v-for="link in session.workspace_links" :key="link.link_id">
              <RouterLink :to="{ name: 'workspace', params: { id: link.workspace_id } }" class="underline">
                {{ link.title }}
              </RouterLink>
              · {{ link.role }} · revision {{ link.revision }}
              <span v-if="link.stale" class="text-warning">(workspace changed)</span>
            </li>
          </ul>
        </div>
      </template>

      <template v-else-if="section === 'findings'">
        <h2 class="text-lg font-semibold">Saved findings</h2>
        <FindingGroups :findings="analyticalFindings" :workspace-links="session.workspace_links" />
      </template>

      <template v-else-if="section === 'comparisons'">
        <h2 class="text-lg font-semibold">Scenario comparisons</h2>
        <FindingGroups
          :findings="comparisonFindings"
          :workspace-links="session.workspace_links"
          test-id-prefix="comparison-finding"
        />
      </template>

      <template v-else-if="section === 'observations'">
        <h2 class="text-lg font-semibold">Observations &amp; discussion</h2>
        <p v-if="brief.observations.length === 0 && brief.discussion_points.length === 0" class="text-sm text-text-secondary">
          No observations or discussion points.
        </p>
        <ul v-if="brief.observations.length" class="flex flex-col gap-2">
          <li v-for="observation in brief.observations" :key="observation.observation_id" class="text-sm">
            <p class="whitespace-pre-wrap">{{ observation.text }}</p>
            <p class="font-mono text-xs text-text-secondary">Coach-authored · {{ observation.created_at }}</p>
          </li>
        </ul>
        <div v-if="brief.discussion_points.length">
          <h3 class="text-sm font-medium">Discussion points</h3>
          <ul class="list-disc pl-5 text-sm">
            <li v-for="point in brief.discussion_points" :key="point">{{ point }}</li>
          </ul>
        </div>
      </template>

      <template v-else-if="section === 'plans'">
        <h2 class="text-lg font-semibold">Tactical plans</h2>
        <div class="grid gap-3 sm:grid-cols-2">
          <section v-if="brief.opponent_tendencies">
            <h3 class="text-sm font-medium">Opponent tendencies</h3>
            <p class="whitespace-pre-wrap text-sm">{{ brief.opponent_tendencies }}</p>
          </section>
          <section v-if="brief.risks">
            <h3 class="text-sm font-medium">Risks</h3>
            <p class="whitespace-pre-wrap text-sm">{{ brief.risks }}</p>
          </section>
          <section v-if="brief.tactical_plans">
            <h3 class="text-sm font-medium">Tactical plans</h3>
            <p class="whitespace-pre-wrap text-sm">{{ brief.tactical_plans }}</p>
          </section>
          <section v-if="brief.training_priorities">
            <h3 class="text-sm font-medium">Training priorities</h3>
            <p class="whitespace-pre-wrap text-sm">{{ brief.training_priorities }}</p>
          </section>
          <section v-if="brief.strategy_notes || session.strategy_links.length">
            <h3 class="text-sm font-medium">Strategy Playbook references</h3>
            <p v-if="brief.strategy_notes" class="whitespace-pre-wrap text-sm">{{ brief.strategy_notes }}</p>
            <ul class="list-disc pl-5 text-sm">
              <li v-for="link in session.strategy_links" :key="link.strategy_id">{{ link.title }} · {{ link.category }}</li>
            </ul>
          </section>
          <section v-if="brief.drill_notes || session.drill_links.length">
            <h3 class="text-sm font-medium">Decision Drill references</h3>
            <p v-if="brief.drill_notes" class="whitespace-pre-wrap text-sm">{{ brief.drill_notes }}</p>
            <ul class="list-disc pl-5 text-sm">
              <li v-for="link in session.drill_links" :key="link.drill_id">
                {{ link.title }} · {{ link.source_kind === 'recorded_synthetic' ? 'recorded synthetic' : 'coach-authored' }}
              </li>
            </ul>
          </section>
        </div>
        <p
          v-if="!brief.opponent_tendencies && !brief.risks && !brief.tactical_plans && !brief.training_priorities && !brief.strategy_notes && !brief.drill_notes && session.strategy_links.length === 0 && session.drill_links.length === 0"
          class="text-sm text-text-secondary"
        >
          No tactical plans recorded.
        </p>
      </template>

      <template v-else-if="section === 'checklist'">
        <h2 class="text-lg font-semibold">Checklist</h2>
        <p v-if="brief.checklist.length === 0" class="text-sm text-text-secondary">No checklist items.</p>
        <ul v-else class="flex flex-col gap-1 text-sm">
          <li v-for="item in brief.checklist" :key="item.item_id" class="flex items-center gap-2">
            <span aria-hidden="true">{{ item.done ? '[x]' : '[ ]' }}</span>
            <span :class="item.done ? 'line-through text-text-secondary' : ''">{{ item.label }}</span>
          </li>
        </ul>
      </template>

      <template v-else-if="section === 'questions'">
        <h2 class="text-lg font-semibold">Outstanding questions</h2>
        <p v-if="brief.outstanding_questions.length === 0" class="text-sm text-text-secondary">No outstanding questions.</p>
        <ul v-else class="flex flex-col gap-1 text-sm">
          <li v-for="question in brief.outstanding_questions" :key="question.question_id" class="flex items-center gap-2">
            <span aria-hidden="true">{{ question.resolved ? '[x]' : '[ ]' }}</span>
            <span :class="question.resolved ? 'line-through text-text-secondary' : ''">{{ question.text }}</span>
            <Badge v-if="question.resolved" variant="outline">Resolved</Badge>
          </li>
        </ul>
      </template>
    </section>
  </article>

  <div v-else-if="session && draft" class="flex flex-col gap-5">
    <PageHero
      image="/assets/matchbraid/coach-brief.webp"
      position="center center"
      compact
      eyebrow="Match briefing"
      title="Coach Brief"
      :description="`${session.our_team} vs ${session.opponent} · revision ${session.revision} · saved explicitly`"
    >
      <template #actions>
        <RouterLink
          :to="{ name: 'preparation-brief-present', params: { id: session.session_id } }"
          :class="buttonVariants({ variant: 'outline', size: 'sm' })"
          data-testid="open-presentation"
        >
          Presentation view
        </RouterLink>
        <Button size="sm" :disabled="saving" data-testid="brief-save" @click="saveBrief">
          {{ saving ? 'Saving…' : 'Save brief' }}
        </Button>
      </template>
    </PageHero>

    <ErrorState
      v-if="saveError"
      :title="isConflict ? 'This preparation changed since you opened the brief' : 'The Coach Brief was not saved'"
      :error="saveError"
      :retry="isConflict ? load : undefined"
    />
    <p v-if="savedMessage" role="status" class="text-sm text-success" data-testid="brief-saved">{{ savedMessage }}</p>

    <Card data-testid="section-outline">
      <CardHeader>
        <CardTitle>Section order</CardTitle>
        <CardDescription>Reorder the seven sections with the up/down controls. The saved order drives this editor and the presentation.</CardDescription>
      </CardHeader>
      <CardContent>
        <ol class="flex flex-col gap-1">
          <li
            v-for="(section, index) in draft.section_order"
            :key="section"
            class="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2 text-sm"
            :data-testid="`section-order-${section}`"
          >
            <span>{{ index + 1 }}. {{ sectionLabels[section] }}</span>
            <span class="flex gap-1">
              <Button
                variant="ghost"
                size="xs"
                :disabled="index === 0"
                :data-testid="`order-up-${section}`"
                :aria-label="`Move ${sectionLabels[section]} up`"
                @click="moveSection(index, -1)"
              >
                Up
              </Button>
              <Button
                variant="ghost"
                size="xs"
                :disabled="index === draft.section_order.length - 1"
                :data-testid="`order-down-${section}`"
                :aria-label="`Move ${sectionLabels[section]} down`"
                @click="moveSection(index, 1)"
              >
                Down
              </Button>
            </span>
          </li>
        </ol>
      </CardContent>
    </Card>

    <template v-for="(section, index) in draft.section_order" :key="section">
      <Card :data-testid="`edit-section-${section}`">
        <CardHeader>
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div>
              <CardTitle>{{ sectionLabels[section] }}</CardTitle>
              <CardDescription>Position {{ index + 1 }} of {{ draft.section_order.length }}</CardDescription>
            </div>
            <div class="flex gap-1">
              <Button
                variant="ghost"
                size="xs"
                :disabled="index === 0"
                :data-testid="`move-up-${section}`"
                @click="moveSection(index, -1)"
              >
                Up
              </Button>
              <Button
                variant="ghost"
                size="xs"
                :disabled="index === draft.section_order.length - 1"
                :data-testid="`move-down-${section}`"
                @click="moveSection(index, 1)"
              >
                Down
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent class="flex flex-col gap-3">
          <template v-if="section === 'context'">
            <dl class="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
              <dt class="text-text-secondary">Match</dt>
              <dd>{{ session.our_team }} vs {{ session.opponent }} · {{ session.planned_match_date }} · Bo{{ session.best_of }}</dd>
              <dt class="text-text-secondary">Historical period</dt>
              <dd>{{ session.historical_period }}</dd>
              <dt class="text-text-secondary">Tournament context</dt>
              <dd>{{ session.tournament_context }}</dd>
              <dt class="text-text-secondary">Linked workspaces</dt>
              <dd>
                <span v-if="session.workspace_links.length === 0">None</span>
                <span v-else>{{ session.workspace_links.map((link) => link.title).join(', ') }}</span>
              </dd>
            </dl>
            <div class="flex flex-col gap-1.5">
              <Label for="brief-title">Brief title</Label>
              <Input id="brief-title" v-model="draft.title" maxlength="120" data-testid="brief-title" />
            </div>
            <div class="flex flex-col gap-1.5">
              <Label for="brief-summary">Summary</Label>
              <Textarea id="brief-summary" v-model="draft.summary" maxlength="4000" data-testid="brief-summary" />
            </div>
          </template>

          <template v-else-if="section === 'findings'">
            <FindingGroups :findings="analyticalFindings" :workspace-links="session.workspace_links" />
          </template>

          <template v-else-if="section === 'comparisons'">
            <FindingGroups
              :findings="comparisonFindings"
              :workspace-links="session.workspace_links"
              test-id-prefix="comparison-finding"
            />
          </template>

          <template v-else-if="section === 'observations'">
            <div class="flex flex-col gap-2">
              <Label for="observation-input">Add coach observation</Label>
              <div class="flex flex-wrap gap-2">
                <Input
                  id="observation-input"
                  v-model="newObservation"
                  maxlength="2000"
                  class="min-w-64 flex-1"
                  placeholder="Coach-authored observation"
                  data-testid="observation-input"
                  @keydown.enter.prevent="addObservation"
                />
                <Button variant="outline" size="sm" data-testid="add-observation" @click="addObservation">Add</Button>
              </div>
              <ul class="flex flex-col gap-2">
                <li v-for="observation in draft.observations" :key="observation.observation_id" class="flex flex-col gap-1 rounded-md border p-2">
                  <Textarea
                    v-model="observation.text"
                    maxlength="2000"
                    :data-testid="`observation-text-${observation.observation_id}`"
                  />
                  <div class="flex items-center justify-between gap-2">
                    <span class="font-mono text-xs text-text-secondary">Coach-authored · {{ observation.created_at }}</span>
                    <Button variant="ghost" size="xs" :data-testid="`remove-observation-${observation.observation_id}`" @click="removeObservation(observation.observation_id)">
                      Remove
                    </Button>
                  </div>
                </li>
              </ul>
            </div>

            <div class="flex flex-col gap-2">
              <Label for="discussion-input">Discussion points</Label>
              <div class="flex flex-wrap gap-2">
                <Input
                  id="discussion-input"
                  v-model="newDiscussion"
                  maxlength="500"
                  class="min-w-64 flex-1"
                  placeholder="Point for staff discussion"
                  data-testid="discussion-input"
                  @keydown.enter.prevent="addDiscussion"
                />
                <Button variant="outline" size="sm" data-testid="add-discussion" @click="addDiscussion">Add</Button>
              </div>
              <ul class="flex flex-col gap-1">
                <li
                  v-for="(point, pointIndex) in draft.discussion_points"
                  :key="`${pointIndex}:${point}`"
                  class="flex items-center gap-2"
                >
                  <Input v-model="draft.discussion_points[pointIndex]" maxlength="500" class="flex-1" />
                  <Button variant="ghost" size="xs" :data-testid="`remove-discussion-${pointIndex}`" @click="removeDiscussion(pointIndex)">
                    Remove
                  </Button>
                </li>
              </ul>
            </div>
          </template>

          <template v-else-if="section === 'plans'">
            <div class="grid gap-3 lg:grid-cols-2">
              <div class="flex flex-col gap-1.5">
                <Label for="brief-tendencies">Opponent tendencies</Label>
                <Textarea id="brief-tendencies" v-model="draft.opponent_tendencies" maxlength="4000" data-testid="brief-tendencies" />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="brief-risks">Risks</Label>
                <Textarea id="brief-risks" v-model="draft.risks" maxlength="4000" data-testid="brief-risks" />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="brief-tactical-plans">Tactical plans</Label>
                <Textarea id="brief-tactical-plans" v-model="draft.tactical_plans" maxlength="4000" data-testid="brief-tactical-plans" />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="brief-training-priorities">Training priorities</Label>
                <Textarea
                  id="brief-training-priorities"
                  v-model="draft.training_priorities"
                  maxlength="4000"
                  data-testid="brief-training-priorities"
                />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="brief-strategy-notes">Strategy Playbook references</Label>
                <Textarea
                  id="brief-strategy-notes"
                  v-model="draft.strategy_notes"
                  maxlength="4000"
                  data-testid="brief-strategy-notes"
                />
                <p v-if="session.strategy_links.length" class="text-xs text-text-secondary">
                  Attached: {{ session.strategy_links.map((link) => link.title).join(', ') }}
                </p>
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="brief-drill-notes">Decision Drill references</Label>
                <Textarea
                  id="brief-drill-notes"
                  v-model="draft.drill_notes"
                  maxlength="4000"
                  data-testid="brief-drill-notes"
                />
                <p v-if="session.drill_links.length" class="text-xs text-text-secondary">
                  Attached: {{ session.drill_links.map((link) => link.title).join(', ') }}
                </p>
              </div>
            </div>
          </template>

          <template v-else-if="section === 'checklist'">
            <div class="flex flex-wrap gap-2">
              <Input
                v-model="newChecklist"
                maxlength="240"
                class="min-w-64 flex-1"
                placeholder="Checklist item"
                aria-label="New checklist item"
                data-testid="checklist-input"
                @keydown.enter.prevent="addChecklist"
              />
              <Button variant="outline" size="sm" data-testid="add-checklist" @click="addChecklist">Add</Button>
            </div>
            <p v-if="draft.checklist.length === 0" class="text-sm text-text-secondary">No checklist items yet.</p>
            <ul v-else class="flex flex-col gap-2">
              <li v-for="item in draft.checklist" :key="item.item_id" class="flex flex-wrap items-center gap-2 rounded-md border p-2">
                <input
                  :id="`checklist-done-${item.item_id}`"
                  v-model="item.done"
                  type="checkbox"
                  class="size-4"
                  :data-testid="`checklist-done-${item.item_id}`"
                />
                <Label :for="`checklist-done-${item.item_id}`" class="sr-only">Done</Label>
                <Input v-model="item.label" maxlength="240" class="min-w-48 flex-1" :data-testid="`checklist-label-${item.item_id}`" />
                <Button variant="ghost" size="xs" :data-testid="`remove-checklist-${item.item_id}`" @click="removeChecklist(item.item_id)">
                  Remove
                </Button>
              </li>
            </ul>
          </template>

          <template v-else-if="section === 'questions'">
            <div class="flex flex-wrap gap-2">
              <Input
                v-model="newQuestion"
                maxlength="500"
                class="min-w-64 flex-1"
                placeholder="Question to resolve before the match"
                aria-label="New outstanding question"
                data-testid="question-input"
                @keydown.enter.prevent="addQuestion"
              />
              <Button variant="outline" size="sm" data-testid="add-question" @click="addQuestion">Add</Button>
            </div>
            <p v-if="draft.outstanding_questions.length === 0" class="text-sm text-text-secondary">No outstanding questions yet.</p>
            <ul v-else class="flex flex-col gap-2">
              <li v-for="question in draft.outstanding_questions" :key="question.question_id" class="flex flex-wrap items-center gap-2 rounded-md border p-2">
                <input
                  :id="`question-resolved-${question.question_id}`"
                  v-model="question.resolved"
                  type="checkbox"
                  class="size-4"
                  :data-testid="`question-resolved-${question.question_id}`"
                />
                <Label :for="`question-resolved-${question.question_id}`" class="sr-only">Resolved</Label>
                <Input v-model="question.text" maxlength="500" class="min-w-48 flex-1" :data-testid="`question-text-${question.question_id}`" />
                <Button variant="ghost" size="xs" :data-testid="`remove-question-${question.question_id}`" @click="removeQuestion(question.question_id)">
                  Remove
                </Button>
              </li>
            </ul>
          </template>
        </CardContent>
      </Card>
    </template>

    <div class="flex flex-wrap items-center gap-2">
      <Button :disabled="saving" data-testid="brief-save-bottom" @click="saveBrief">
        {{ saving ? 'Saving…' : 'Save brief' }}
      </Button>
      <p v-if="savedMessage" role="status" class="text-sm text-success">{{ savedMessage }}</p>
    </div>
  </div>
</template>