<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import {
  ApiError,
  type ComponentEntry,
  type StudioGenerationResult,
  type StudioStatus,
  type WorkspaceSpec,
  type WorkspaceValidation,
} from '@/api/client'
import { useApi } from '@/api/inject'
import ErrorState from '@/components/ErrorState.vue'
import PageHero from '@/components/hero/PageHero.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'
import { gameNames } from '@/components/status'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import WorkspaceBuilder from '@/components/builder/WorkspaceBuilder.vue'
import WorkspaceCanvas from '@/renderer/WorkspaceCanvas.vue'
import { useUiStore } from '@/stores/ui'

const api = useApi()
const router = useRouter()
const ui = useUiStore()

const SESSION_KEY = 'matchbraid.studio.session'

function loadSessionId(): string {
  const existing = globalThis.sessionStorage?.getItem(SESSION_KEY)
  if (existing && /^[a-f0-9]{32}$/.test(existing)) return existing
  const created = globalThis.crypto.randomUUID().replace(/-/g, '')
  globalThis.sessionStorage?.setItem(SESSION_KEY, created)
  return created
}

const sessionId = ref(loadSessionId())
const intent = ref('')
const status = ref<StudioStatus | null>(null)
const result = ref<StudioGenerationResult | null>(null)
const candidate = ref<WorkspaceSpec | null>(null)
const validation = ref<WorkspaceValidation | null>(null)
const catalog = ref<ComponentEntry[]>([])
const editor = ref('')
const revise = ref(true)
const generating = ref(false)
const saving = ref(false)
const error = ref<ApiError | null>(null)
let generationTicket = 0
const message = ref<string | null>(null)

const promptExamples = computed(() =>
  ui.selectedGame === 'valorant'
    ? [
        'Show map performance and attack/defense round performance for my team, with a comparison chart and a data table.',
        'Create a utility workspace with ability-cast locations, density, and team/player/agent/ability comparison.',
        'Combine operator-related events and first-elimination patterns by map, player, agent, and round phase.',
      ]
    : [
        'Show champion usage by team and champion with a distribution chart and a data table.',
        'Create a workspace with champion pool overlap and patch intelligence side by side, filtered by team and patch.',
        'Show opponent performance and side performance for the selected team, with recent games and win-rate denominators.',
      ],
)

const canGenerate = computed(
  () =>
    status.value?.enabled === true &&
    intent.value.trim().length >= 8 &&
    !generating.value,
)
const canSave = computed(
  () =>
    candidate.value !== null &&
    validation.value !== null &&
    ['ready', 'partial'].includes(validation.value.status) &&
    !saving.value,
)
const unsupported = computed(() => result.value?.unsupported_reasons ?? [])

async function refreshStatus(): Promise<void> {
  try {
    status.value = await api.studioStatus(sessionId.value)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : null
  }
}

async function loadCatalog(): Promise<void> {
  try {
    catalog.value = await api.components(ui.selectedGame)
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : null
  }
}

async function generate(): Promise<void> {
  if (!canGenerate.value) return
  const ticket = ++generationTicket
  const requestedGame = ui.selectedGame
  const base = revise.value ? candidate.value : null
  generating.value = true
  error.value = null
  message.value = null
  try {
    const response = await api.generateWorkspace({
      intent: intent.value.trim(),
      game: requestedGame,
      session_id: sessionId.value,
      base_spec: base,
    })
    if (ticket !== generationTicket || requestedGame !== ui.selectedGame) return
    if (response.game !== requestedGame) {
      error.value = new ApiError({
        status: 0,
        code: 'UNEXPECTED_RESPONSE',
        message: 'The generated workspace belongs to a different game and was discarded.',
      })
      return
    }
    result.value = response
    if (response.candidate) {
      candidate.value = response.candidate
      validation.value = response.validation
      editor.value = JSON.stringify(response.candidate, null, 2)
      message.value = response.status === 'candidate' ? 'Candidate generated and server-validated.' : null
    } else {
      candidate.value = null
      validation.value = null
      editor.value = ''
    }
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : null
  } finally {
    generating.value = false
    await refreshStatus()
  }
}

async function applyEdits(): Promise<void> {
  error.value = null
  message.value = null
  let parsed: unknown
  try {
    parsed = JSON.parse(editor.value)
  } catch {
    error.value = new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'The specification is not valid JSON.' })
    return
  }
  try {
    const checked = await api.validateWorkspace(parsed)
    validation.value = checked
    if (checked.status !== 'invalid') {
      candidate.value = parsed as WorkspaceSpec
      message.value = 'Edits validated. Save explicitly to create the workspace.'
    }
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : null
  }
}

async function save(): Promise<void> {
  if (!candidate.value || !canSave.value) return
  saving.value = true
  error.value = null
  try {
    const checked = await api.validateWorkspace(candidate.value)
    validation.value = checked
    if (checked.status === 'invalid') return
    const record = await api.createWorkspace(candidate.value)
    await router.push({ name: 'workspace', params: { id: record.id } })
  } catch (caught) {
    error.value = caught instanceof ApiError ? caught : null
  } finally {
    saving.value = false
  }
}

function onVisualBuilderUpdate(next: WorkspaceSpec): void {
  candidate.value = next
  editor.value = JSON.stringify(next, null, 2)
}

function onVisualBuilderValidation(checked: WorkspaceValidation | null): void {
  validation.value = checked
}

function clearCandidate(): void {
  generationTicket += 1
  result.value = null
  candidate.value = null
  validation.value = null
  editor.value = ''
  message.value = null
  error.value = null
}

watch(
  () => ui.selectedGame,
  () => {
    generationTicket += 1
    clearCandidate()
    void loadCatalog()
  },
)

onMounted(() => {
  void refreshStatus()
  void loadCatalog()
})
</script>

<template>
  <div class="flex flex-col gap-6">
    <PageHero
      image="/assets/matchbraid/braid-studio.webp"
      position="center center"
      eyebrow="AI-assisted or manual"
      title="Braid Studio"
      description="Describe a coaching workspace. The server compiles a typed proposal from registered capabilities, validates it, and saves only when you explicitly choose."
    />

    <Card data-testid="studio-status">
      <CardHeader>
        <CardTitle>Runtime AI</CardTitle>
        <CardDescription>Generation is optional; saved workspaces keep working with AI disabled.</CardDescription>
      </CardHeader>
      <CardContent class="flex flex-wrap items-center gap-2">
        <template v-if="status">
          <StatusIndicator :tone="status.enabled ? 'success' : 'neutral'" :label="status.enabled ? `Provider: ${status.provider}` : 'Runtime AI disabled'" />
          <StatusIndicator
            v-if="status.provider_type === 'simulation'"
            tone="warning"
            label="Simulation provider — deterministic tests only"
            data-testid="studio-simulation-label"
          />
          <StatusIndicator v-if="status.model" tone="neutral" :label="`Model: ${status.model}`" />
          <span class="font-mono text-xs text-text-secondary" data-testid="studio-usage">
            {{ status.usage.request_count }} requests · {{ status.usage.prompt_tokens + status.usage.completion_tokens }} tokens
          </span>
        </template>
        <span v-else class="text-sm text-text-secondary">Checking Studio status…</span>
      </CardContent>
    </Card>

    <Card>
      <CardHeader>
        <CardTitle>Describe the workspace</CardTitle>
        <CardDescription>
          Use registered metrics, components, filters, and rules only. No GRID records or query results are sent.
        </CardDescription>
      </CardHeader>
      <CardContent class="flex flex-col gap-4">
        <div class="flex flex-col gap-2">
          <Label for="studio-intent">Coaching request</Label>
          <Textarea
            id="studio-intent"
            v-model="intent"
            rows="4"
            maxlength="4000"
            placeholder="Example: Show champion usage by team with a chart and table, filtered by team and patch."
            data-testid="studio-request"
          />
          <div class="flex flex-wrap gap-2" aria-label="Example coaching requests">
            <Button
              v-for="example in promptExamples"
              :key="example"
              variant="outline"
              size="sm"
              class="h-auto whitespace-normal text-left"
              @click="intent = example"
            >
              {{ example }}
            </Button>
          </div>
          <p class="text-xs text-text-secondary">Game: {{ gameNames[ui.selectedGame] ?? ui.selectedGame }} · {{ intent.length }}/4000 characters</p>
          <p class="text-xs text-warning" data-testid="studio-privacy-warning">
            {{ status?.privacy_notice ?? 'Do not paste restricted records, credentials, or private scenario content into prompts.' }}
          </p>
        </div>
        <label v-if="candidate" class="flex items-center gap-2 text-sm">
          <input v-model="revise" type="checkbox" data-testid="studio-revise-toggle" />
          Revise the current candidate with this follow-up instruction
        </label>
        <div class="flex flex-wrap gap-2">
          <Button :disabled="!canGenerate" data-testid="studio-generate" @click="generate">
            {{ generating ? 'Generating…' : revise && candidate ? 'Revise workspace' : 'Generate workspace' }}
          </Button>
          <Button variant="outline" :disabled="!candidate" @click="clearCandidate">Clear</Button>
        </div>
        <p v-if="status && !status.enabled" class="text-sm text-text-secondary" data-testid="studio-disabled">
          Runtime AI is disabled on this server. Predefined tools and saved workspaces remain available.
        </p>
      </CardContent>
    </Card>

    <ErrorState v-if="error" title="Studio request failed" :error="error" />

    <Card v-if="unsupported.length > 0" data-testid="studio-unsupported">
      <CardHeader>
        <CardTitle>Unsupported request</CardTitle>
        <CardDescription>No substitute metric or fabricated capability was created.</CardDescription>
      </CardHeader>
      <CardContent>
        <ul class="list-disc pl-5 text-sm">
          <li v-for="reason in unsupported" :key="reason.code">
            <span class="font-mono text-xs">{{ reason.code }}</span> — {{ reason.message }}
          </li>
        </ul>
      </CardContent>
    </Card>

    <template v-if="candidate && validation">
      <Card>
        <CardHeader>
          <CardTitle>Validation findings</CardTitle>
          <CardDescription>Server-side validation is authoritative; model claims are ignored.</CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-2" data-testid="studio-validation">
          <StatusIndicator
            :tone="validation.status === 'invalid' ? 'error' : validation.status === 'ready' ? 'success' : 'warning'"
            :label="`Candidate: ${validation.status}`"
          />
          <p v-if="message" role="status" class="text-sm text-text-secondary">{{ message }}</p>
          <ul v-if="validation.issues.length > 0" class="list-disc pl-5 text-xs text-text-secondary">
            <li v-for="issue in validation.issues" :key="`${issue.code}:${issue.field_path}`">
              <span class="font-mono">{{ issue.field_path ?? 'spec' }}</span> — {{ issue.message }}
            </li>
          </ul>
          <div class="flex flex-wrap gap-2">
            <Button :disabled="!canSave" data-testid="studio-save" @click="save">
              {{ saving ? 'Saving…' : 'Save as workspace' }}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Visual builder</CardTitle>
          <CardDescription>
            Continue editing this AI-generated candidate with the same controls used by the standalone
            builder. Save explicitly when the candidate is ready.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <WorkspaceBuilder
            :model-value="candidate"
            mode="embedded"
            :allow-save="false"
            :show-preview="false"
            :show-validation="false"
            :show-advanced="false"
            @update:model-value="onVisualBuilderUpdate"
            @update:validation="onVisualBuilderValidation"
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Specification inspector</CardTitle>
          <CardDescription>Edit the candidate JSON, validate it, then save explicitly.</CardDescription>
        </CardHeader>
        <CardContent class="flex flex-col gap-2">
          <Textarea v-model="editor" rows="16" class="font-mono text-xs" data-testid="studio-spec-editor" />
          <div>
            <Button variant="outline" data-testid="studio-apply-edits" @click="applyEdits">Validate edits</Button>
          </div>
        </CardContent>
      </Card>

      <section aria-label="Generated workspace preview" class="flex flex-col gap-2">
        <h2 class="text-sm font-medium text-text-secondary">Preview</h2>
        <p class="rounded-md border border-warning/50 bg-warning/10 p-2 text-xs" data-testid="structural-preview-notice">
          Structural preview only. Save through the normal workspace flow to run analytical queries.
        </p>
        <WorkspaceCanvas :spec="candidate" :validation="validation" :catalog="catalog" structural-preview />
      </section>
    </template>
  </div>
</template>
