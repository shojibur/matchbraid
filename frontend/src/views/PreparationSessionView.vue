<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import {
  ApiError,
  type DrillSummary,
  type PreparationSession,
  type SavedFinding,
  type StrategySummary,
  type WorkspaceLink,
  type WorkspaceSummary,
} from '@/api/client'
import { useApi } from '@/api/inject'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import { emptyStateArt } from '@/assets/interactive'
import PageHero from '@/components/hero/PageHero.vue'
import TeamIdentity from '@/components/TeamIdentity.vue'
import { gameNames } from '@/components/status'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { classificationFor } from '@/findings/classification'
import { snapshotPreview, snapshotSample, snapshotSource } from '@/findings/findingCapture'
import { usePreparationStore } from '@/stores/preparation'

const props = defineProps<{ id: string }>()
const api = useApi()
const store = usePreparationStore()

const status = ref<'loading' | 'ready' | 'error'>('loading')
const loadError = ref<ApiError | null>(null)
const session = ref<PreparationSession | null>(null)
const saving = ref(false)
const saveError = ref<ApiError | null>(null)
const savedMessage = ref<string | null>(null)

const workspaces = ref<WorkspaceSummary[]>([])
const workspaceError = ref<ApiError | null>(null)
const linking = ref(false)
const linkError = ref<ApiError | null>(null)
const linkMessage = ref<string | null>(null)
const linkForm = reactive({
  workspace_id: '',
  role: 'scouting' as WorkspaceLink['role'],
  scenario_id: '',
})

const findingError = ref<ApiError | null>(null)
const noteDrafts = ref<Record<string, string>>({})
const drills = ref<DrillSummary[]>([])
const strategies = ref<StrategySummary[]>([])
const drillToLink = ref('')
const strategyToLink = ref('')

const form = reactive({
  title: '',
  our_team: '',
  opponent: '',
  planned_match_date: '',
  best_of: 3 as 1 | 3 | 5,
  coach_notes: '',
  historical_period: 'Unavailable',
  tournament_context: 'Unavailable',
  objectives: '',
  status: 'draft' as 'draft' | 'ready',
})

const isConflict = computed(() => saveError.value?.code === 'REVISION_CONFLICT')
const availableWorkspaces = computed(() => workspaces.value)

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function syncForm(value: PreparationSession): void {
  form.title = value.title
  form.our_team = value.our_team
  form.opponent = value.opponent
  form.planned_match_date = value.planned_match_date
  form.best_of = value.best_of
  form.coach_notes = value.coach_notes
  form.historical_period = value.historical_period
  form.tournament_context = value.tournament_context
  form.objectives = value.objectives.join('\n')
  form.status = value.status
}

function syncNoteDrafts(value: PreparationSession): void {
  const next: Record<string, string> = {}
  for (const finding of value.findings) next[finding.finding_id] = finding.note
  noteDrafts.value = next
}

async function loadWorkspaces(game: PreparationSession['game']): Promise<void> {
  workspaceError.value = null
  try {
    const page = await api.listWorkspaces({ game })
    workspaces.value = page.items
    if (!page.items.some((item) => item.id === linkForm.workspace_id)) {
      linkForm.workspace_id = page.items[0]?.id ?? ''
    }
  } catch (caught) {
    workspaceError.value = asError(caught)
  }
}

async function load(): Promise<void> {
  status.value = 'loading'
  loadError.value = null
  savedMessage.value = null
  saveError.value = null
  try {
    const opened = await store.openSession(api, props.id)
    session.value = opened
    syncForm(opened)
    syncNoteDrafts(opened)
    await loadWorkspaces(opened.game)
    const [drillList, strategyList] = await Promise.all([
      api.listDrills(opened.game),
      api.listStrategies({ game: opened.game }),
    ])
    drills.value = drillList.items
    strategies.value = strategyList.items
    status.value = 'ready'
  } catch (caught) {
    loadError.value = asError(caught)
    status.value = 'error'
  }
}

watch(() => props.id, load, { immediate: true })

async function saveSession(): Promise<void> {
  const current = session.value
  if (!current) return
  saving.value = true
  saveError.value = null
  savedMessage.value = null
  try {
    const updated = await store.updateSession(api, current.session_id, {
      expected_revision: current.revision,
      title: form.title.trim(),
      our_team: form.our_team.trim(),
      opponent: form.opponent.trim(),
      planned_match_date: form.planned_match_date,
      best_of: form.best_of,
      coach_notes: form.coach_notes,
      historical_period: form.historical_period.trim() || 'Unavailable',
      tournament_context: form.tournament_context.trim() || 'Unavailable',
      objectives: form.objectives
        .split('\n')
        .map((item) => item.trim())
        .filter(Boolean),
      status: form.status,
    })
    session.value = updated
    syncForm(updated)
    syncNoteDrafts(updated)
    savedMessage.value = `Preparation saved as revision ${updated.revision}.`
  } catch (caught) {
    saveError.value = asError(caught)
  } finally {
    saving.value = false
  }
}

async function linkWorkspace(): Promise<void> {
  const current = session.value
  if (!current || !linkForm.workspace_id) return
  linking.value = true
  linkError.value = null
  linkMessage.value = null
  try {
    const updated = await store.linkWorkspace(api, current.session_id, {
      expected_revision: current.revision,
      workspace_id: linkForm.workspace_id,
      role: linkForm.role,
      scenario_id: linkForm.scenario_id.trim() || null,
    })
    session.value = updated
    syncNoteDrafts(updated)
    linkMessage.value = `Workspace linked at revision ${updated.revision}.`
  } catch (caught) {
    linkError.value = asError(caught)
  } finally {
    linking.value = false
  }
}

async function unlinkWorkspace(link: WorkspaceLink): Promise<void> {
  const current = session.value
  if (!current) return
  linkError.value = null
  linkMessage.value = null
  try {
    const updated = await store.unlinkWorkspace(api, current.session_id, link.link_id, current.revision)
    session.value = updated
    syncNoteDrafts(updated)
    linkMessage.value = `Workspace unlinked at revision ${updated.revision}.`
  } catch (caught) {
    linkError.value = asError(caught)
  }
}

async function attachDrill(): Promise<void> {
  if (!session.value || !drillToLink.value) return
  await api.linkDrillPreparation(drillToLink.value, session.value.session_id)
  drillToLink.value = ''
  await load()
}

async function detachDrill(drillId: string): Promise<void> {
  if (!session.value) return
  await api.unlinkDrillPreparation(drillId, session.value.session_id)
  await load()
}

async function attachStrategy(): Promise<void> {
  if (!session.value || !strategyToLink.value) return
  await api.linkStrategyPreparation(strategyToLink.value, session.value.session_id)
  strategyToLink.value = ''
  await load()
}

async function detachStrategy(strategyId: string): Promise<void> {
  if (!session.value) return
  await api.unlinkStrategyPreparation(strategyId, session.value.session_id)
  await load()
}

async function saveFindingNote(finding: SavedFinding): Promise<void> {
  const current = session.value
  if (!current) return
  findingError.value = null
  try {
    const updated = await store.updateFindingNote(api, current.session_id, finding.finding_id, {
      expected_revision: current.revision,
      note: noteDrafts.value[finding.finding_id] ?? '',
    })
    session.value = updated
    syncNoteDrafts(updated)
  } catch (caught) {
    findingError.value = asError(caught)
  }
}

async function deleteFinding(finding: SavedFinding): Promise<void> {
  const current = session.value
  if (!current || !window.confirm('Delete this saved finding? Its preserved snapshot will be removed.')) return
  findingError.value = null
  try {
    const updated = await store.deleteFinding(api, current.session_id, finding.finding_id, current.revision)
    session.value = updated
    syncNoteDrafts(updated)
  } catch (caught) {
    findingError.value = asError(caught)
  }
}

function sourceLine(finding: SavedFinding): string {
  const source = snapshotSource(finding)
  return [
    source.metricName ?? finding.title,
    source.workspaceId ? `workspace ${source.workspaceId}` : null,
    source.instanceId ? `instance ${source.instanceId}` : null,
    source.datasetVersion ? `dataset ${source.datasetVersion}` : null,
  ]
    .filter(Boolean)
    .join(' · ')
}

function sampleLine(finding: SavedFinding): string {
  const sample = snapshotSample(finding)
  if (!sample || sample.eligible === null || sample.inScope === null) return 'Sample details unavailable in the snapshot.'
  return `${sample.eligible} eligible of ${sample.inScope} games in scope (${sample.excluded ?? 0} excluded)`
}

function workspaceLinked(finding: SavedFinding): boolean {
  const workspaceId = snapshotSource(finding).workspaceId
  if (!workspaceId) return true
  return session.value?.workspace_links.some((link) => link.workspace_id === workspaceId) ?? false
}
</script>

<template>
  <LoadingState v-if="status === 'loading'" label="Opening preparation" />
  <ErrorState
    v-else-if="status === 'error'"
    title="The preparation session could not be opened"
    :error="loadError"
    :retry="load"
  />
  <div v-else-if="session" class="flex flex-col gap-6">
    <PageHero
      image="/assets/matchbraid/match-preparation.webp"
      position="center 55%"
      :eyebrow="gameNames[session.game] ?? session.game"
      :title="session.title"
    >
      <div class="flex flex-wrap items-center gap-2 text-sm text-white/85">
        <TeamIdentity :name="session.our_team" size="md" />
        <span>vs</span>
        <TeamIdentity :name="session.opponent" size="md" />
      </div>
      <template #actions>
        <RouterLink :to="{ name: 'prepare' }" :class="buttonVariants({ variant: 'ghost', size: 'sm' })">
          All preparation
        </RouterLink>
        <Badge :variant="session.status === 'ready' ? 'default' : 'outline'" data-testid="session-status">
          {{ session.status === 'ready' ? 'Ready' : 'Draft' }}
        </Badge>
        <Badge variant="outline" data-testid="session-revision">Revision {{ session.revision }}</Badge>
        <Button variant="outline" size="sm" data-testid="open-brief" @click="$router.push({ name: 'preparation-brief', params: { id: session.session_id } })">
          Coach Brief
        </Button>
      </template>
    </PageHero>

    <ErrorState
      v-if="saveError"
      :title="isConflict ? 'This preparation changed since you opened it' : 'The preparation was not saved'"
      :error="saveError"
      :retry="isConflict ? load : undefined"
    />

    <Card data-testid="preparation-journey">
      <CardContent class="grid gap-3 pt-6 md:grid-cols-3">
        <div>
          <p class="text-sm font-medium">1. Link workspaces</p>
          <p class="text-xs text-text-secondary">Attach scouting, draft, or generated workspaces.</p>
          <a href="#linked-workspaces" class="text-xs underline">Go to linked workspaces</a>
        </div>
        <div>
          <p class="text-sm font-medium">2. Save findings</p>
          <p class="text-xs text-text-secondary">Capture evidence-backed observations and rule findings.</p>
          <a href="#saved-findings" class="text-xs underline">Go to saved findings</a>
        </div>
        <div>
          <p class="text-sm font-medium">3. Complete the brief</p>
          <p class="text-xs text-text-secondary">Assemble a read-only brief for staff review.</p>
          <RouterLink
            :to="{ name: 'preparation-brief-present', params: { id: session.session_id } }"
            class="text-xs underline"
          >
            Open presentation
          </RouterLink>
        </div>
      </CardContent>
    </Card>

    <div class="grid gap-4 xl:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Session context</CardTitle>
          <CardDescription>Edit the approved planning fields. Context without a connected catalog stays explicit.</CardDescription>
        </CardHeader>
        <CardContent>
          <form class="flex flex-col gap-3" data-testid="session-edit-form" @submit.prevent="saveSession">
            <div class="flex flex-col gap-1.5">
              <Label for="session-title">Title</Label>
              <Input id="session-title" v-model="form.title" maxlength="120" data-testid="session-title" />
            </div>
            <div class="grid gap-3 sm:grid-cols-2">
              <div class="flex flex-col gap-1.5">
                <Label for="session-our-team">Our team</Label>
                <Input id="session-our-team" v-model="form.our_team" maxlength="80" data-testid="session-our-team" />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="session-opponent">Opponent</Label>
                <Input id="session-opponent" v-model="form.opponent" maxlength="80" data-testid="session-opponent" />
              </div>
            </div>
            <div class="grid gap-3 sm:grid-cols-3">
              <div class="flex flex-col gap-1.5">
                <Label for="session-date">Match date</Label>
                <Input id="session-date" v-model="form.planned_match_date" type="date" data-testid="session-date" />
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="session-best-of">Series</Label>
                <select
                  id="session-best-of"
                  v-model="form.best_of"
                  class="h-9 rounded-md border bg-transparent px-3 text-sm"
                  data-testid="session-best-of"
                >
                  <option v-for="format in [1, 3, 5]" :key="format" :value="format" class="bg-elevated">Bo{{ format }}</option>
                </select>
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="session-state">Status</Label>
                <select
                  id="session-state"
                  v-model="form.status"
                  class="h-9 rounded-md border bg-transparent px-3 text-sm"
                  data-testid="session-state"
                >
                  <option value="draft" class="bg-elevated">Draft</option>
                  <option value="ready" class="bg-elevated">Ready</option>
                </select>
              </div>
            </div>
            <div class="flex flex-col gap-1.5">
              <Label for="session-notes">Coach notes</Label>
              <Textarea id="session-notes" v-model="form.coach_notes" maxlength="4000" data-testid="session-notes" />
            </div>
            <div class="grid gap-3 sm:grid-cols-2">
              <div class="flex flex-col gap-1.5">
                <Label for="session-historical-period">Historical period</Label>
                <Input
                  id="session-historical-period"
                  v-model="form.historical_period"
                  maxlength="160"
                  data-testid="session-historical-period"
                />
                <p class="text-xs text-text-secondary">No approved period catalog is connected.</p>
              </div>
              <div class="flex flex-col gap-1.5">
                <Label for="session-tournament-context">Tournament context</Label>
                <Input
                  id="session-tournament-context"
                  v-model="form.tournament_context"
                  maxlength="160"
                  data-testid="session-tournament-context"
                />
                <p class="text-xs text-text-secondary">No tournament feed is connected.</p>
              </div>
            </div>
            <div class="flex flex-col gap-1.5">
              <Label for="session-objectives">Objectives (one per line)</Label>
              <Textarea id="session-objectives" v-model="form.objectives" data-testid="session-objectives" />
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <Button type="submit" :disabled="saving" data-testid="save-preparation">
                {{ saving ? 'Saving…' : 'Save preparation' }}
              </Button>
              <p v-if="savedMessage" role="status" class="text-sm text-success" data-testid="preparation-saved">
                {{ savedMessage }}
              </p>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card id="linked-workspaces">
        <CardHeader>
          <CardTitle>Linked workspaces</CardTitle>
          <CardDescription>
            Link an existing workspace for {{ gameNames[session.game] ?? session.game }}. Scenario IDs are optional.
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-3">
          <ErrorState v-if="workspaceError" title="Workspaces could not be listed" :error="workspaceError" />
          <form class="grid gap-2 sm:grid-cols-2" data-testid="link-workspace-form" @submit.prevent="linkWorkspace">
            <div class="flex flex-col gap-1.5">
              <Label for="link-workspace">Workspace</Label>
              <select
                id="link-workspace"
                v-model="linkForm.workspace_id"
                class="h-9 rounded-md border bg-transparent px-3 text-sm"
                data-testid="link-workspace-select"
              >
                <option value="" disabled class="bg-elevated">Select a workspace</option>
                <option v-for="workspace in availableWorkspaces" :key="workspace.id" :value="workspace.id" class="bg-elevated">
                  {{ workspace.title }} · revision {{ workspace.revision }}
                </option>
              </select>
            </div>
            <div class="flex flex-col gap-1.5">
              <Label for="link-role">Role</Label>
              <select
                id="link-role"
                v-model="linkForm.role"
                class="h-9 rounded-md border bg-transparent px-3 text-sm"
                data-testid="link-role-select"
              >
                <option value="scouting" class="bg-elevated">Scouting</option>
                <option value="draft" class="bg-elevated">Draft</option>
                <option value="generated" class="bg-elevated">Generated</option>
                <option value="other" class="bg-elevated">Other</option>
              </select>
            </div>
            <div class="flex flex-col gap-1.5 sm:col-span-2">
              <Label for="link-scenario">Scenario ID (optional)</Label>
              <Input
                id="link-scenario"
                v-model="linkForm.scenario_id"
                placeholder="e.g. baseline"
                data-testid="link-scenario-input"
              />
            </div>
            <div class="sm:col-span-2">
              <Button type="submit" size="sm" :disabled="!linkForm.workspace_id || linking" data-testid="link-workspace">
                {{ linking ? 'Linking…' : 'Link workspace' }}
              </Button>
            </div>
          </form>
          <p v-if="linkMessage" role="status" class="text-sm text-success" data-testid="link-message">{{ linkMessage }}</p>
          <ErrorState
            v-if="linkError"
            :title="linkError.code === 'REVISION_CONFLICT' ? 'This preparation changed since you opened it' : 'The workspace link was not saved'"
            :error="linkError"
            :retry="linkError.code === 'REVISION_CONFLICT' ? load : undefined"
          />
          <EmptyState
            v-if="session.workspace_links.length === 0"
            title="No linked workspaces"
            description="Link an existing workspace above to keep it with this preparation."
          />
          <ul v-else class="flex flex-col gap-2" data-testid="linked-workspaces">
            <li
              v-for="link in session.workspace_links"
              :key="link.link_id"
              class="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2 text-sm"
              :data-testid="`workspace-link-${link.link_id}`"
            >
              <div class="min-w-0">
                <RouterLink
                  :to="{ name: 'workspace', params: { id: link.workspace_id }, query: { preparation: session.session_id } }"
                  class="font-medium hover:underline"
                >
                  {{ link.title }}
                </RouterLink>
                <p class="font-mono text-xs text-text-secondary">
                  {{ link.role }} · workspace revision {{ link.revision }} · {{ link.workspace_id }}
                </p>
                <p v-if="link.scenario_id" class="font-mono text-xs text-text-secondary">
                  scenario {{ link.scenario_id }}
                </p>
                <p v-if="link.stale" class="text-xs text-warning" data-testid="workspace-link-stale">
                  Workspace changed since it was linked.
                </p>
              </div>
              <Button
                variant="ghost"
                size="sm"
                :data-testid="`unlink-workspace-${link.link_id}`"
                @click="unlinkWorkspace(link)"
              >
                Unlink
              </Button>
            </li>
          </ul>
        </CardContent>
      </Card>

      <Card id="coaching-links">
        <CardHeader>
          <CardTitle>Decision Drills and strategies</CardTitle>
          <CardDescription>
            Attach coach-led drills and reusable strategies to this preparation and Coach Brief.
          </CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-3">
          <div class="flex flex-wrap items-end gap-2">
            <select v-model="drillToLink" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
              <option value="">Select drill</option>
              <option v-for="drill in drills" :key="drill.drill_id" :value="drill.drill_id">
                {{ drill.title }}
              </option>
            </select>
            <Button variant="outline" size="sm" data-testid="attach-drill" @click="attachDrill">Attach drill</Button>
          </div>
          <ul class="flex flex-col gap-1 text-sm">
            <li v-for="link in session.drill_links" :key="link.drill_id" class="flex items-center gap-2">
              <RouterLink :to="{ name: 'drills' }" class="font-medium hover:underline">{{ link.title }}</RouterLink>
              <Badge variant="outline">{{ link.source_kind }}</Badge>
              <Button variant="ghost" size="sm" @click="detachDrill(link.drill_id)">Remove</Button>
            </li>
          </ul>
          <div class="flex flex-wrap items-end gap-2">
            <select v-model="strategyToLink" class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm">
              <option value="">Select strategy</option>
              <option v-for="strategy in strategies" :key="strategy.strategy_id" :value="strategy.strategy_id">
                {{ strategy.title }}
              </option>
            </select>
            <Button variant="outline" size="sm" data-testid="attach-strategy" @click="attachStrategy">Attach strategy</Button>
          </div>
          <ul class="flex flex-col gap-1 text-sm">
            <li v-for="link in session.strategy_links" :key="link.strategy_id" class="flex items-center gap-2">
              <RouterLink :to="{ name: 'playbook' }" class="font-medium hover:underline">{{ link.title }}</RouterLink>
              <Badge variant="outline">{{ link.category }}</Badge>
              <Button variant="ghost" size="sm" @click="detachStrategy(link.strategy_id)">Remove</Button>
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>

    <Card id="saved-findings">
      <CardHeader>
        <CardTitle>Saved findings</CardTitle>
        <CardDescription>
          Each finding keeps its server-resolved evidence snapshot. Notes are coach-authored and never change the snapshot.
        </CardDescription>
      </CardHeader>
      <CardContent class="flex flex-col gap-3">
        <ErrorState v-if="findingError" title="The finding could not be updated" :error="findingError" />
        <EmptyState
          v-if="session.findings.length === 0"
          title="No saved findings"
          description="Open a linked workspace, inspect an analytical result or rule assessment, and save a finding."
          :image="emptyStateArt.findings"
        />
        <ul v-else class="flex flex-col gap-3" data-testid="saved-findings">
          <li
            v-for="finding in session.findings"
            :key="finding.finding_id"
            class="flex flex-col gap-2 rounded-lg border p-3"
            :data-testid="`finding-${finding.finding_id}`"
          >
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p class="font-medium">{{ finding.title }}</p>
                <p class="font-mono text-xs text-text-secondary">{{ finding.evidence_ref }} · {{ finding.kind }}</p>
              </div>
              <Badge variant="outline" :data-testid="`finding-classification-${finding.finding_id}`">
                {{ classificationFor(finding.classification).label }}
              </Badge>
            </div>
            <p class="text-xs text-text-secondary">{{ sourceLine(finding) }}</p>
            <p class="text-xs text-text-secondary">{{ sampleLine(finding) }}</p>
            <p v-if="!workspaceLinked(finding)" class="text-xs text-warning" data-testid="finding-workspace-gone">
              The source workspace is no longer linked. The preserved snapshot remains available below.
            </p>
            <div class="flex flex-col gap-1.5">
              <Label :for="`finding-note-${finding.finding_id}`">Coach note</Label>
              <Textarea
                :id="`finding-note-${finding.finding_id}`"
                v-model="noteDrafts[finding.finding_id]"
                maxlength="4000"
                :data-testid="`finding-note-${finding.finding_id}`"
              />
            </div>
            <div class="flex flex-wrap gap-2">
              <Button
                variant="outline"
                size="sm"
                :data-testid="`save-finding-note-${finding.finding_id}`"
                @click="saveFindingNote(finding)"
              >
                Save note
              </Button>
              <Button
                variant="ghost"
                size="sm"
                :data-testid="`delete-finding-${finding.finding_id}`"
                @click="deleteFinding(finding)"
              >
                Delete
              </Button>
            </div>
            <details class="text-xs" :data-testid="`finding-snapshot-${finding.finding_id}`">
              <summary class="cursor-pointer font-medium">Snapshot preview (raw JSON)</summary>
              <pre class="mt-2 max-h-64 overflow-auto rounded-md border bg-app p-2 font-mono text-[11px]">{{ snapshotPreview(finding) }}</pre>
            </details>
          </li>
        </ul>
      </CardContent>
    </Card>
  </div>
</template>