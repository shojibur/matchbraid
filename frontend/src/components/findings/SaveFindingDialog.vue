<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { ApiError, type GameId, type PreparationSession, type PreparationSummary } from '@/api/client'
import { useApi } from '@/api/inject'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { classificationFor } from '@/findings/classification'
import type { FindingCapture } from '@/findings/findingCapture'

const props = defineProps<{
  capture: FindingCapture
  game: GameId
  defaultSessionId?: string | null
}>()
const emit = defineEmits<{
  close: []
  saved: [session: PreparationSession]
}>()

const api = useApi()
const status = ref<'loading' | 'ready' | 'error'>('loading')
const loadError = ref<ApiError | null>(null)
const sessions = ref<PreparationSummary[]>([])
const selectedId = ref('')
const selectedSession = ref<PreparationSession | null>(null)
const note = ref('')
const saving = ref(false)
const saveError = ref<ApiError | null>(null)
const savedSession = ref<PreparationSession | null>(null)

const selectedSummary = computed(() => sessions.value.find((item) => item.session_id === selectedId.value) ?? null)
const workspaceLinked = computed(
  () => selectedSession.value?.workspace_links.some((link) => link.workspace_id === props.capture.workspaceId) ?? false,
)
const isConflict = computed(() => saveError.value?.code === 'REVISION_CONFLICT')
const canSave = computed(
  () =>
    !!selectedSession.value &&
    props.capture.verified &&
    workspaceLinked.value &&
    !saving.value &&
    note.value.length <= 4000,
)

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

async function loadSession(id: string): Promise<void> {
  if (!id) {
    selectedSession.value = null
    return
  }
  try {
    selectedSession.value = await api.getPreparation(id)
    saveError.value = null
  } catch (caught) {
    saveError.value = asError(caught)
  }
}

async function selectSession(id: string): Promise<void> {
  selectedId.value = id
  selectedSession.value = null
  await loadSession(id)
}

async function loadSessions(): Promise<void> {
  status.value = 'loading'
  loadError.value = null
  try {
    const items = (await api.listPreparations()).items
    const matching = items
      .filter((item) => item.game === props.game)
      .sort((left, right) => right.updated_at.localeCompare(left.updated_at))
    sessions.value = matching
    let preferred = matching.some((item) => item.session_id === props.defaultSessionId)
      ? (props.defaultSessionId ?? '')
      : (matching[0]?.session_id ?? '')
    if (props.defaultSessionId && !matching.some((item) => item.session_id === props.defaultSessionId)) {
      try {
        const direct = await api.getPreparation(props.defaultSessionId)
        if (direct.game === props.game) {
          sessions.value = [
            {
              session_id: direct.session_id,
              revision: direct.revision,
              data_mode: direct.data_mode,
              game: direct.game,
              title: direct.title,
              our_team: direct.our_team,
              opponent: direct.opponent,
              planned_match_date: direct.planned_match_date,
              best_of: direct.best_of,
              status: direct.status,
              updated_at: direct.updated_at,
              drill_links: direct.drill_links,
              strategy_links: direct.strategy_links,
            },
            ...matching,
          ]
          preferred = direct.session_id
        }
      } catch {
        // The requested session is not available; fall back to the recent matching session.
      }
    }
    selectedId.value = preferred
    await loadSession(preferred)
    status.value = 'ready'
  } catch (caught) {
    loadError.value = asError(caught)
    status.value = 'error'
  }
}

async function refresh(): Promise<void> {
  await loadSessions()
}

async function save(): Promise<void> {
  const current = selectedSession.value
  if (!current || !canSave.value) return
  saving.value = true
  saveError.value = null
  try {
    const updated = await api.savePreparationFinding(current.session_id, {
      expected_revision: current.revision,
      evidence_ref: props.capture.evidenceRef,
      workspace_id: props.capture.workspaceId,
      instance_id: props.capture.instanceId,
      note: note.value,
    })
    selectedSession.value = updated
    savedSession.value = updated
    emit('saved', updated)
  } catch (caught) {
    saveError.value = asError(caught)
  } finally {
    saving.value = false
  }
}

onMounted(loadSessions)
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" @click.self="emit('close')">
    <section
      role="dialog"
      aria-modal="true"
      aria-labelledby="save-finding-title"
      class="flex max-h-full w-full max-w-lg flex-col gap-4 overflow-y-auto rounded-lg border bg-sidebar p-5 text-sm shadow-xl"
      data-testid="save-finding-dialog"
      @keydown.escape="emit('close')"
    >
      <header class="flex items-start justify-between gap-3">
        <div>
          <h2 id="save-finding-title" class="text-base font-semibold">Save finding to Match Preparation</h2>
          <p class="text-xs text-text-secondary">The server resolves and preserves the evidence snapshot.</p>
        </div>
        <Button variant="ghost" size="sm" aria-label="Close save finding" data-testid="save-finding-close" @click="emit('close')">
          Close
        </Button>
      </header>

      <LoadingState v-if="status === 'loading'" label="Loading preparation sessions" />
      <ErrorState v-else-if="status === 'error'" title="Preparation sessions could not be loaded" :error="loadError" :retry="refresh" />

      <template v-else-if="savedSession">
        <div role="status" class="flex flex-col gap-2 rounded-md border border-success/50 bg-success/10 p-3" data-testid="save-finding-success">
          <p class="font-medium">Finding saved to {{ savedSession.title }}.</p>
          <p class="text-xs text-text-secondary">Session revision {{ savedSession.revision }}.</p>
          <RouterLink
            :to="{ name: 'preparation', params: { id: savedSession.session_id } }"
            class="font-medium underline"
            data-testid="save-finding-session-link"
          >
            Open preparation session
          </RouterLink>
        </div>
        <div class="flex justify-end">
          <Button variant="outline" size="sm" @click="emit('close')">Done</Button>
        </div>
      </template>

      <template v-else>
        <EmptyState
          v-if="sessions.length === 0"
          title="No preparation session for this game"
          description="Create a preparation session first, then save this finding into it."
          data-testid="save-finding-empty"
        >
          <RouterLink :to="{ name: 'prepare' }" class="font-medium underline">Create a preparation session</RouterLink>
        </EmptyState>
        <template v-else>
          <div class="flex flex-col gap-1.5">
            <Label for="save-finding-session">Preparation session</Label>
            <select
              id="save-finding-session"
              class="h-9 rounded-md border bg-transparent px-3 text-sm"
              :value="selectedId"
              data-testid="save-finding-session"
              @change="selectSession(($event.target as HTMLSelectElement).value)"
            >
              <option v-for="item in sessions" :key="item.session_id" :value="item.session_id" class="bg-elevated">
                {{ item.title }} · {{ item.our_team }} vs {{ item.opponent }} · revision {{ item.revision }}
              </option>
            </select>
            <p v-if="selectedSummary" class="text-xs text-text-secondary">
              {{ selectedSummary.game }} · Bo{{ selectedSummary.best_of }} · {{ selectedSummary.planned_match_date }}
            </p>
          </div>

          <div class="flex flex-col gap-1.5">
            <Label for="save-finding-title-input">Finding title</Label>
            <Input
              id="save-finding-title-input"
              :model-value="capture.title"
              readonly
              data-testid="save-finding-title"
            />
            <p class="text-xs text-text-secondary">Title is derived from the resolved evidence record by the server.</p>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <Badge variant="outline" data-testid="save-finding-classification">
              {{ classificationFor(capture.classification).label }}
            </Badge>
            <span class="text-xs text-text-secondary">{{ capture.contextLabel }}</span>
          </div>

          <p
            v-if="selectedSession && !workspaceLinked"
            class="rounded-md border border-warning/50 bg-warning/10 p-2 text-xs text-warning"
            data-testid="save-finding-workspace-warning"
          >
            This workspace is not linked to the selected session. Link it from the preparation overview first.
          </p>
          <p
            v-else-if="!capture.verified"
            class="rounded-md border border-warning/50 bg-warning/10 p-2 text-xs text-warning"
            data-testid="save-finding-unverified-warning"
          >
            Save the scenario in its workspace before preserving this finding. Unsaved or unbound evidence cannot be
            attributed to a workspace.
          </p>

          <div class="flex flex-col gap-1.5">
            <Label for="save-finding-note">Coach note</Label>
            <Textarea
              id="save-finding-note"
              v-model="note"
              maxlength="4000"
              placeholder="Why this finding matters for the match plan"
              data-testid="save-finding-note"
            />
          </div>

          <ErrorState
            v-if="saveError"
            :title="isConflict ? 'The preparation changed before the finding was saved' : 'The finding was not saved'"
            :error="saveError"
            :retry="isConflict ? refresh : undefined"
          />

          <div class="flex justify-end gap-2">
            <Button variant="ghost" size="sm" @click="emit('close')">Cancel</Button>
            <Button size="sm" :disabled="!canSave" data-testid="save-finding-submit" @click="save">
              {{ saving ? 'Saving…' : 'Save finding' }}
            </Button>
          </div>
        </template>
      </template>
    </section>
  </div>
</template>