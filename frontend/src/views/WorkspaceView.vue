<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useWorkspaceQueries } from '@/analytics/useWorkspaceQueries'
import {
  ApiError,
  type ComponentEntry,
  type FilterOption,
  type WorkspaceRecord,
  type WorkspaceValidation,
} from '@/api/client'
import { useApi } from '@/api/inject'
import ContextFilterBar from '@/components/analytics/ContextFilterBar.vue'
import EvidenceDrawer from '@/components/analytics/EvidenceDrawer.vue'
import ErrorState from '@/components/ErrorState.vue'
import SaveFindingDialog from '@/components/findings/SaveFindingDialog.vue'
import LoadingState from '@/components/LoadingState.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'
import { validationPresentation } from '@/components/status'
import { buttonVariants } from '@/components/ui/button'
import { Button } from '@/components/ui/button'
import HeroBackdrop from '@/components/hero/HeroBackdrop.vue'
import { Textarea } from '@/components/ui/textarea'
import WorkspaceHeader from '@/components/WorkspaceHeader.vue'
import WorkspaceCanvas from '@/renderer/WorkspaceCanvas.vue'
import type { FindingCapture } from '@/findings/findingCapture'
import { useDraftStore } from '@/stores/draft'

const props = defineProps<{ id: string }>()
const api = useApi()
const router = useRouter()
const route = useRoute()

type Tab = 'canvas' | 'specification'
const tab = ref<Tab>('canvas')
const status = ref<'loading' | 'ready' | 'error'>('loading')
const loadError = ref<ApiError | null>(null)
const record = ref<WorkspaceRecord | null>(null)
const catalog = ref<ComponentEntry[]>([])
const filterOptions = ref<Record<string, FilterOption[]>>({})
const evidenceRef = ref<string | null>(null)
const findingCapture = ref<FindingCapture | null>(null)
const filterMessage = ref<string | null>(null)
const queries = useWorkspaceQueries(api, record)
const draftStore = useDraftStore()
const scenarioSaving = ref(false)
const scenarioMessage = ref<string | null>(null)
const scenarioError = ref<string | null>(null)

// Specification editor (transient UI state, never persisted until an explicit save).
const draft = ref('')
const draftValidation = ref<WorkspaceValidation | null>(null)
const editorError = ref<string | null>(null)
const actionError = ref<ApiError | null>(null)
const saving = ref(false)
const savedMessage = ref<string | null>(null)

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function resetDraft(): void {
  draft.value = record.value ? JSON.stringify(record.value.spec, null, 2) : ''
  draftValidation.value = null
  editorError.value = null
  actionError.value = null
}

function syncDraftFromRecord(opened: WorkspaceRecord): void {
  const board = opened.spec.components.find((item) => item.component_id === 'draft.selection-board')
  const hasSavedScenarios = (opened.spec.scenarios?.length ?? 0) > 0
  draftStore.initialize(
    opened.spec,
    board?.parameters,
    hasSavedScenarios
      ? {
          workspace_id: opened.id,
          revision: opened.revision,
          spec_digest: opened.content_digest,
          instance_id: board?.instance_id ?? null,
          scenario_digest: null,
          source_scenario_digest: null,
        }
      : null,
  )
  if (board) {
    void draftStore.loadReferenceData(api)
    void draftStore.assess(api)
  }
}

async function load(): Promise<void> {
  status.value = 'loading'
  loadError.value = null
  try {
    const opened = await api.getWorkspace(props.id)
    const game = opened.spec.workspace.game
    const [components, options] = await Promise.all([api.components(game), api.filterOptions(game)])
    catalog.value = components
    filterOptions.value = options.find((entry) => entry.game === game)?.options ?? {}
    evidenceRef.value = null
    findingCapture.value = null
    record.value = opened
    resetDraft()
    syncDraftFromRecord(opened)
    scenarioMessage.value = null
    scenarioError.value = null
    status.value = 'ready'
  } catch (caught) {
    loadError.value = asError(caught)
    status.value = 'error'
  }
}

watch(() => props.id, load, { immediate: true })

function parseDraft(): unknown {
  try {
    editorError.value = null
    return JSON.parse(draft.value) as unknown
  } catch {
    editorError.value = 'The specification is not valid JSON.'
    return undefined
  }
}

async function validateDraft(): Promise<void> {
  savedMessage.value = null
  actionError.value = null
  const candidate = parseDraft()
  if (candidate === undefined) return
  try {
    draftValidation.value = await api.validateWorkspace(candidate)
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function saveDraft(): Promise<void> {
  if (!record.value) return
  savedMessage.value = null
  actionError.value = null
  const candidate = parseDraft()
  if (candidate === undefined) return
  saving.value = true
  try {
    const validation = await api.validateWorkspace(candidate)
    draftValidation.value = validation
    if (validation.status === 'invalid') return
    const updated = await api.updateWorkspace(
      record.value.id,
      record.value.revision,
      candidate as WorkspaceRecord['spec'],
    )
    const changed = updated.revision !== record.value.revision
    record.value = updated
    resetDraft()
    syncDraftFromRecord(updated)
    savedMessage.value = changed ? `Saved as revision ${updated.revision}.` : 'No changes to save.'
  } catch (caught) {
    actionError.value = asError(caught)
  } finally {
    saving.value = false
  }
}

async function deleteWorkspace(): Promise<void> {
  if (!record.value || !window.confirm('Permanently delete this workspace? This cannot be undone.')) return
  try {
    await api.deleteWorkspace(record.value.id)
    await router.push({ name: 'home' })
  } catch (caught) {
    actionError.value = asError(caught)
  }
}

async function saveScenario(): Promise<void> {
  if (!record.value) return
  scenarioMessage.value = null
  scenarioError.value = null
  scenarioSaving.value = true
  try {
    const updated = await draftStore.save(api, record.value)
    record.value = updated
    draftStore.markSaved(updated)
    resetDraft()
    scenarioMessage.value = `Scenario saved as revision ${updated.revision}.`
  } catch (caught) {
    scenarioError.value = asError(caught).message
  } finally {
    scenarioSaving.value = false
  }
}

function onScenarioUpdated(): void {
  scenarioMessage.value = null
  scenarioError.value = null
}

const isConflict = computed(() => actionError.value?.code === 'REVISION_CONFLICT')
const hasDraftScenario = computed(
  () =>
    draftStore.hasScenario &&
    (record.value?.spec.components.some((item) => item.component_id === 'draft.selection-board') ?? false),
)

const hasQueries = computed(() => queries.executable.value.length > 0)
const hasMetricComponents = computed(
  () => record.value?.spec.components.some((item) => item.metric_id !== null) ?? false,
)
const workspaceHeroImage = computed(() => {
  if (record.value?.spec.workspace.game === 'valorant') {
    return '/assets/matchbraid/valorant-command-center.webp'
  }
  if (record.value?.spec.components.some((component) => component.component_id === 'draft.selection-board')) {
    return '/assets/matchbraid/fearless-draft.webp'
  }
  return '/assets/matchbraid/lol-command-center.webp'
})
const workspaceHeroPosition = computed(() => {
  if (record.value?.spec.workspace.game === 'valorant') return 'left center'
  if (workspaceHeroImage.value.endsWith('fearless-draft.webp')) return 'center 45%'
  return 'right center'
})
const preparationId = computed(() => {
  const value = route.query.preparation
  return typeof value === 'string' ? value : null
})

/** Persist the active filter values as the shared filter defaults (a normal revisioned save). */
async function saveFilters(): Promise<void> {
  if (!record.value) return
  filterMessage.value = null
  actionError.value = null
  saving.value = true
  try {
    // A plain JSON copy: the record is reactive, and structured cloning a reactive proxy throws.
    const spec = JSON.parse(JSON.stringify(record.value.spec)) as WorkspaceRecord['spec']
    for (const shared of spec.shared_filters) shared.default = queries.values.value[shared.filter_id] ?? null
    const updated = await api.updateWorkspace(record.value.id, record.value.revision, spec)
    record.value = updated
    resetDraft()
    filterMessage.value = `Filters saved as revision ${updated.revision}.`
  } catch (caught) {
    actionError.value = asError(caught)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <LoadingState v-if="status === 'loading'" label="Opening workspace" />
  <ErrorState
    v-else-if="status === 'error'"
    :title="loadError?.code === 'WORKSPACE_NOT_FOUND' ? 'Workspace not found' : 'The workspace could not be opened'"
    :error="loadError"
    :retry="load"
  />
  <div v-else-if="record" class="flex flex-col gap-4">
    <HeroBackdrop :image="workspaceHeroImage" :position="workspaceHeroPosition" compact>
      <div class="p-4 md:p-5">
        <WorkspaceHeader :record="record">
          <template #actions>
            <RouterLink :to="{ name: 'builder-edit', params: { id: record.id } }" :class="buttonVariants({ variant: 'outline', size: 'sm' })" data-testid="edit-visually">
              Edit visually
            </RouterLink>
            <Button variant="outline" size="sm" data-testid="delete-workspace" @click="deleteWorkspace">Delete</Button>
          </template>
        </WorkspaceHeader>
      </div>
    </HeroBackdrop>

    <div role="tablist" aria-label="Workspace views" class="flex gap-2">
      <Button
        role="tab"
        :aria-selected="tab === 'canvas'"
        :variant="tab === 'canvas' ? 'secondary' : 'ghost'"
        size="sm"
        data-testid="tab-canvas"
        @click="tab = 'canvas'"
      >
        Canvas
      </Button>
      <Button
        role="tab"
        :aria-selected="tab === 'specification'"
        :variant="tab === 'specification' ? 'secondary' : 'ghost'"
        size="sm"
        data-testid="tab-specification"
        @click="tab = 'specification'"
      >
        Specification
      </Button>
    </div>

    <section v-if="tab === 'canvas'" class="flex flex-col gap-3" aria-label="Workspace canvas">
      <div v-if="record.spec.shared_filters.length && hasMetricComponents" class="flex flex-wrap items-end gap-2">
        <ContextFilterBar
          :filters="record.spec.shared_filters"
          :options="filterOptions"
          :values="queries.values.value"
          :disabled="!hasQueries"
          @change="(filterId, value) => queries.setFilter(filterId, value)"
          @reset="queries.reset"
        />
        <Button
          v-if="hasQueries"
          variant="outline"
          size="sm"
          :disabled="!queries.dirty.value || saving"
          data-testid="save-filters"
          @click="saveFilters"
        >
          Save filters
        </Button>
      </div>
      <p v-if="filterMessage" role="status" class="text-sm text-success" data-testid="filters-saved">{{ filterMessage }}</p>
      <div v-if="hasDraftScenario" class="flex flex-wrap items-center gap-2" data-testid="scenario-actions">
        <Button
          size="sm"
          :disabled="!draftStore.dirty || scenarioSaving"
          data-testid="save-scenario"
          @click="saveScenario"
        >
          {{ scenarioSaving ? 'Saving…' : 'Save scenario' }}
        </Button>
        <span v-if="draftStore.dirty" class="text-xs text-warning">Unsaved scenario changes</span>
        <p v-if="scenarioMessage" role="status" class="text-sm text-success" data-testid="scenario-saved">{{ scenarioMessage }}</p>
        <p v-if="scenarioError" role="alert" class="text-sm text-error" data-testid="scenario-error">{{ scenarioError }}</p>
      </div>
      <ErrorState
        v-if="actionError && tab === 'canvas'"
        :title="isConflict ? 'This workspace changed since you opened it' : 'The request failed'"
        :error="actionError"
        :retry="isConflict ? load : undefined"
      />
      <WorkspaceCanvas
        :spec="record.spec"
        :validation="record.validation"
        :catalog="catalog"
        :queries="queries.states.value"
        :scenario="draftStore.scenario"
        :workspace-id="record.id"
        @inspect-evidence="evidenceRef = $event"
        @scenario-updated="onScenarioUpdated"
        @save-finding="findingCapture = $event"
      />
    </section>

    <section v-else class="flex flex-col gap-3" aria-label="Specification editor">
      <p class="text-sm text-text-secondary">
        Declarative workspace configuration, validated by the server before saving and never executed as code.
      </p>
      <Textarea
        v-model="draft"
        class="min-h-96 font-mono text-xs"
        spellcheck="false"
        aria-label="Workspace configuration JSON"
        data-testid="spec-editor"
      />
      <div class="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" data-testid="validate-spec" @click="validateDraft">Validate</Button>
        <Button size="sm" :disabled="saving" data-testid="save-spec" @click="saveDraft">
          {{ saving ? 'Saving…' : 'Save' }}
        </Button>
        <Button variant="ghost" size="sm" @click="resetDraft">Reset</Button>
      </div>
      <p v-if="editorError" role="alert" class="text-sm text-error" data-testid="editor-error">{{ editorError }}</p>
      <p v-if="savedMessage" role="status" class="text-sm text-success" data-testid="saved-message">{{ savedMessage }}</p>
      <ErrorState
        v-if="actionError"
        :title="isConflict ? 'This workspace changed since you opened it' : 'The request failed'"
        :error="actionError"
        :retry="isConflict ? load : undefined"
      />
      <div v-if="draftValidation" class="flex flex-col gap-2 rounded-lg border p-3" data-testid="draft-validation">
        <StatusIndicator
          :tone="validationPresentation[draftValidation.status].tone"
          :label="validationPresentation[draftValidation.status].label"
        />
        <ul class="flex flex-col gap-1 text-xs">
          <li
            v-for="issue in draftValidation.issues"
            :key="`${issue.code}:${issue.field_path}:${issue.reference_id}`"
            :data-severity="issue.severity"
          >
            <span class="font-mono" :class="issue.severity === 'error' ? 'text-error' : 'text-text-secondary'">
              {{ issue.code }}
            </span>
            <span class="font-mono text-text-secondary"> {{ issue.field_path ?? 'spec' }}</span>
            — {{ issue.message }}
          </li>
        </ul>
      </div>
    </section>
    <EvidenceDrawer :evidence-ref="evidenceRef" @close="evidenceRef = null" />
    <SaveFindingDialog
      v-if="findingCapture"
      :capture="findingCapture"
      :game="record.spec.workspace.game"
      :default-session-id="preparationId"
      @close="findingCapture = null"
    />
  </div>
</template>
