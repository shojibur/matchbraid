<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { useWorkspaceQueries } from '@/analytics/useWorkspaceQueries'
import {
  ApiError,
  type ComponentEntry,
  type ComponentInstance,
  type Metric,
  type PredefinedToolEntry,
  type WorkspaceRecord,
  type WorkspaceSpec,
  type WorkspaceValidation,
} from '@/api/client'
import { useApi } from '@/api/inject'
import {
  availableComponents,
  blankSpec,
  cloneSpec,
  compatibleFilterKinds,
  componentEntry,
  defaultParameters,
  filterLabel,
  findFreePosition,
  metricEntry,
  metricsForComponent,
  newComponent,
  nextFilterId,
  nextLocalId,
  resetSpecFromTool,
  sharedFilterDefaultOptions,
  syncFilters,
  syncRequirements,
  validPosition,
  type DataMode,
} from '@/builder/spec'
import ContextFilterBar from '@/components/analytics/ContextFilterBar.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'
import { gameNames } from '@/components/status'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import WorkspaceCanvas from '@/renderer/WorkspaceCanvas.vue'
import { useConnectionStore } from '@/stores/connection'
import ParameterEditor from './ParameterEditor.vue'

const props = withDefaults(
  defineProps<{
    modelValue: WorkspaceSpec
    mode?: 'builder' | 'embedded'
    savedRecord?: WorkspaceRecord | null
    allowSave?: boolean
    showPreview?: boolean
    showValidation?: boolean
    showAdvanced?: boolean
  }>(),
  {
    mode: 'builder',
    savedRecord: null,
    allowSave: true,
    showPreview: true,
    showValidation: true,
    showAdvanced: true,
  },
)

const emit = defineEmits<{
  'update:modelValue': [spec: WorkspaceSpec]
  'update:validation': [validation: WorkspaceValidation | null]
  saved: [record: WorkspaceRecord]
  'saved-copy': [record: WorkspaceRecord]
}>()

const api = useApi()
const connection = useConnectionStore()
const spec = ref<WorkspaceSpec>(cloneSpec(props.modelValue))
const validation = ref<WorkspaceValidation | null>(null)
const validationError = ref<ApiError | null>(null)
const catalog = ref<ComponentEntry[]>([])
const metrics = ref<Metric[]>([])
const tools = ref<PredefinedToolEntry[]>([])
const filterOptions = ref<Record<string, { value: string; label: string }[]>>({})
const selectedIndex = ref(0)
const selectedTool = ref('')
const newComponentType = ref('')
const newFilterKind = ref('')
const layoutError = ref<string | null>(null)
const filterError = ref<string | null>(null)
const message = ref<string | null>(null)
const saving = ref(false)
const saveError = ref<ApiError | null>(null)
const jsonOpen = ref(false)
const jsonText = ref('')
const jsonError = ref<string | null>(null)
const previewMode = ref<'structural' | 'calculated'>('structural')
const loaded = ref(false)
let validationTicket = 0
let validateTimer: ReturnType<typeof setTimeout> | undefined

const dataMode = computed<DataMode>(() => connection.system?.data_mode ?? 'synthetic')
const game = computed(() => spec.value.workspace.game)
const availableComponentEntries = computed(() =>
  availableComponents(catalog.value, game.value, dataMode.value),
)
const selectedComponent = computed(() => spec.value.components[selectedIndex.value] ?? null)
const selectedComponentEntry = computed(() =>
  selectedComponent.value ? componentEntry(catalog.value, selectedComponent.value.component_id) : undefined,
)
const savedRecord = computed(() => props.savedRecord)
const queries = useWorkspaceQueries(api, savedRecord)
const hasCalculatedPreview = computed(() => props.savedRecord !== null)
const canSave = computed(
  () =>
    props.allowSave &&
    spec.value.components.length > 0 &&
    validation.value !== null &&
    ['ready', 'partial'].includes(validation.value.status) &&
    !saving.value,
)
const gridStyle = computed(() => ({
  gridTemplateColumns: `repeat(${spec.value.layout.columns}, minmax(0, 1fr))`,
  gridAutoRows: `${spec.value.layout.row_height}px`,
  gap: `${Math.min(spec.value.layout.gap, 16)}px`,
  backgroundImage:
    'linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)',
  backgroundSize: `${100 / spec.value.layout.columns}% ${spec.value.layout.row_height}px`,
}))
const filterKindChoices = computed(() => {
  const kinds = Object.keys(filterOptions.value)
  return kinds.filter((kind) =>
    spec.value.components.some((component) =>
      compatibleFilterKinds(component, catalog.value, metrics.value).includes(kind),
    ),
  )
})

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function normalize(): void {
  if (!loaded.value) return
  syncRequirements(spec.value)
  const removed = syncFilters(
    spec.value,
    catalog.value,
    metrics.value,
    new Set(Object.keys(filterOptions.value)),
  )
  if (removed.length > 0) {
    message.value = `Removed incompatible filter${removed.length === 1 ? '' : 's'}: ${removed.join(', ')}.`
  }
}

async function validateNow(): Promise<void> {
  const snapshot = cloneSpec(spec.value)
  const ticket = ++validationTicket
  try {
    const checked = await api.validateWorkspace(snapshot)
    if (ticket !== validationTicket) return
    validation.value = checked
    validationError.value = null
    emit('update:validation', checked)
  } catch (caught) {
    if (ticket !== validationTicket) return
    validationError.value = asError(caught)
  }
}

function scheduleValidation(): void {
  if (validateTimer !== undefined) clearTimeout(validateTimer)
  validateTimer = setTimeout(() => {
    void validateNow()
  }, 200)
}

async function loadCatalog(): Promise<void> {
  try {
    const [componentEntries, metricEntries, options, predefined] = await Promise.all([
      api.components(game.value),
      api.metrics(game.value),
      api.filterOptions(game.value),
      api.predefinedTools(game.value),
    ])
    catalog.value = componentEntries
    metrics.value = metricEntries
    tools.value = predefined
    filterOptions.value = options.find((entry) => entry.game === game.value)?.options ?? {}
    loaded.value = true
    if (!newComponentType.value) {
      newComponentType.value = availableComponentEntries.value[0]?.component_id ?? ''
    }
    if (!newFilterKind.value) newFilterKind.value = filterKindChoices.value[0] ?? ''
    normalize()
    await validateNow()
  } catch (caught) {
    validationError.value = asError(caught)
  }
}

function setSpec(next: WorkspaceSpec): void {
  spec.value = next
  selectedIndex.value = 0
  layoutError.value = null
  filterError.value = null
  message.value = null
  normalize()
  void validateNow()
}

function startBlank(): void {
  setSpec(blankSpec(game.value))
}

function startFromTool(toolId: string): void {
  const tool = tools.value.find((entry) => entry.tool_id === toolId)
  if (!tool) return
  selectedTool.value = toolId
  setSpec(resetSpecFromTool(tool))
}

function selectComponent(index: number): void {
  selectedIndex.value = index
}

function addComponent(): void {
  const entry = availableComponentEntries.value.find(
    (component) => component.component_id === newComponentType.value,
  )
  if (!entry) return
  const compatible = metricsForComponent(entry.component_id, metrics.value, game.value, dataMode.value)
  const metric = entry.metric_mode === 'none' ? null : (compatible[0] ?? null)
  if (entry.metric_mode !== 'none' && metric === null) {
    layoutError.value = 'No available metric is compatible with that component in the active data mode.'
    return
  }
  const position = findFreePosition(spec.value, entry.metric_mode === 'none' ? 12 : 6, entry.metric_mode === 'none' ? 14 : 10)
  spec.value.components.push(
    newComponent(
      spec.value,
      entry,
      metrics.value,
      tools.value,
      metric?.metric_id ?? null,
      position,
    ),
  )
  selectedIndex.value = spec.value.components.length - 1
  normalize()
}

function duplicateComponent(index: number): void {
  const source = spec.value.components[index]
  if (!source) return
  const copy = cloneSpec(source)
  copy.instance_id = nextLocalId(spec.value, source.instance_id)
  copy.position = findFreePosition(spec.value, source.position.w, source.position.h)
  spec.value.components.push(copy)
  selectedIndex.value = spec.value.components.length - 1
  normalize()
}

function removeComponent(index: number): void {
  spec.value.components.splice(index, 1)
  selectedIndex.value = Math.max(0, Math.min(selectedIndex.value, spec.value.components.length - 1))
  normalize()
}

function allPositionsValid(candidate: WorkspaceSpec): boolean {
  return candidate.components.every((component, index) =>
    validPosition(candidate, index, component.position),
  )
}

function swapPlacements(from: number, to: number): void {
  if (from === to || from < 0 || to < 0 || from >= spec.value.components.length || to >= spec.value.components.length) {
    return
  }
  const candidate = cloneSpec(spec.value)
  const fromComponent = candidate.components[from]
  const toComponent = candidate.components[to]
  if (!fromComponent || !toComponent) return
  const fromPosition = fromComponent.position
  fromComponent.position = toComponent.position
  toComponent.position = fromPosition
  if (!allPositionsValid(candidate)) {
    layoutError.value = 'That move would overlap another component or leave the grid.'
    return
  }
  const [component] = candidate.components.splice(from, 1)
  if (!component) return
  candidate.components.splice(to, 0, component)
  spec.value.components = candidate.components
  selectedIndex.value = to
  layoutError.value = null
}

function moveComponent(index: number, dx: number, dy: number): void {
  const component = spec.value.components[index]
  if (!component) return
  const candidate = {
    ...component.position,
    x: component.position.x + dx,
    y: component.position.y + dy,
  }
  if (!validPosition(spec.value, index, candidate)) {
    layoutError.value = 'That move would overlap another component or leave the grid.'
    return
  }
  component.position = candidate
  layoutError.value = null
}

function resizeComponent(index: number, dw: number, dh: number): void {
  const component = spec.value.components[index]
  if (!component) return
  const candidate = {
    ...component.position,
    w: component.position.w + dw,
    h: component.position.h + dh,
  }
  if (!validPosition(spec.value, index, candidate)) {
    layoutError.value = 'That size would overlap another component or leave the grid.'
    return
  }
  component.position = candidate
  layoutError.value = null
}

function updatePosition(index: number, patch: Partial<ComponentInstance['position']>): void {
  const component = spec.value.components[index]
  if (!component) return
  const candidate = { ...component.position, ...patch }
  if (!validPosition(spec.value, index, candidate)) {
    layoutError.value = 'The position must stay inside the grid and avoid overlap.'
    return
  }
  component.position = candidate
  layoutError.value = null
}

function onDragStart(event: DragEvent, index: number): void {
  event.dataTransfer?.setData('text/plain', String(index))
  event.dataTransfer?.setDragImage(event.currentTarget as Element, 12, 12)
}

function onDrop(event: DragEvent, target: number): void {
  const raw = event.dataTransfer?.getData('text/plain')
  if (raw === undefined || raw === '') return
  const source = Number(raw)
  if (!Number.isInteger(source) || !Number.isInteger(target)) return
  swapPlacements(source, target)
}

function changeComponentType(index: number, componentId: string): void {
  const current = spec.value.components[index]
  const entry = componentEntry(catalog.value, componentId)
  if (!current || !entry) return
  const compatible = metricsForComponent(componentId, metrics.value, game.value, dataMode.value)
  const metric = entry.metric_mode === 'none' ? null : (compatible[0] ?? null)
  if (entry.metric_mode !== 'none' && metric === null) return
  spec.value.components[index] = newComponent(
    spec.value,
    entry,
    metrics.value,
    tools.value,
    metric?.metric_id ?? null,
    current.position,
    current.instance_id,
  )
  normalize()
}

function changeMetric(index: number, metricId: string): void {
  const component = spec.value.components[index]
  const entry = componentEntry(catalog.value, component?.component_id ?? '')
  const metric = metricEntry(metrics.value, metricId || null)
  if (!component || !entry) return
  component.metric_id = metricId || null
  component.required_capabilities = metric ? [...metric.required_capabilities] : []
  component.parameters = defaultParameters(entry, metricId || null)
  normalize()
}

function updateParameters(index: number, parameters: Record<string, unknown>): void {
  const component = spec.value.components[index]
  if (!component) return
  component.parameters = parameters as ComponentInstance['parameters']
}

function toggleClassification(index: number, classification: string, event: Event): void {
  const component = spec.value.components[index]
  if (!component) return
  const checked = (event.target as HTMLInputElement).checked
  const current = [...component.evidence_policy.allowed_classifications]
  const position = current.indexOf(classification as never)
  if (checked && position < 0) current.push(classification as never)
  if (!checked && position >= 0) {
    if (current.length === 1) return
    current.splice(position, 1)
  }
  component.evidence_policy.allowed_classifications = current
}

function compatibleComponentsForFilter(kind: string): ComponentInstance[] {
  return spec.value.components.filter((component) =>
    compatibleFilterKinds(component, catalog.value, metrics.value).includes(kind),
  )
}

function addFilter(): void {
  const kind = newFilterKind.value
  if (!kind) return
  const scope = compatibleComponentsForFilter(kind)
  if (scope.length === 0) {
    filterError.value = 'No component in this workspace supports that filter.'
    return
  }
  spec.value.shared_filters.push({
    filter_id: nextFilterId(spec.value, kind),
    kind,
    label: filterLabel(kind),
    default: null,
    component_scope: scope.map((component) => component.instance_id),
  })
  filterError.value = null
  normalize()
}

function removeFilter(index: number): void {
  spec.value.shared_filters.splice(index, 1)
  normalize()
}

function toggleFilterScope(index: number, instanceId: string, event: Event): void {
  const filter = spec.value.shared_filters[index]
  if (!filter) return
  const checked = (event.target as HTMLInputElement).checked
  const next = new Set(filter.component_scope)
  if (checked) next.add(instanceId)
  else next.delete(instanceId)
  if (next.size === 0) {
    filterError.value = 'A filter needs at least one component. Remove the filter instead.'
    return
  }
  filter.component_scope = [...next]
  filterError.value = null
  normalize()
}

function resetFilterDefaults(): void {
  for (const filter of spec.value.shared_filters) filter.default = null
  message.value = 'Filter defaults reset to All; save to persist.'
}

function openJson(): void {
  jsonOpen.value = true
  jsonText.value = JSON.stringify(spec.value, null, 2)
  jsonError.value = null
}

function applyJson(): void {
  try {
    const parsed = JSON.parse(jsonText.value) as WorkspaceSpec
    setSpec(parsed)
    jsonOpen.value = false
  } catch {
    jsonError.value = 'The specification is not valid JSON.'
  }
}

async function save(copy = false): Promise<void> {
  if (!props.allowSave) return
  saveError.value = null
  message.value = null
  const candidate = cloneSpec(spec.value)
  syncRequirements(candidate)
  if (copy) {
    candidate.workspace.id = null
    candidate.workspace.revision = 1
    candidate.workspace.title = `${candidate.workspace.title} copy`.slice(0, 120)
  }
  normalize()
  saving.value = true
  try {
    const checked = await api.validateWorkspace(candidate)
    validation.value = checked
    emit('update:validation', checked)
    if (checked.status === 'invalid' || candidate.components.length === 0) return
    const record =
      props.savedRecord !== null && !copy
        ? await api.updateWorkspace(props.savedRecord.id, props.savedRecord.revision, candidate)
        : await api.createWorkspace(candidate)
    message.value = copy
      ? `Saved a reusable copy as revision ${record.revision}.`
      : `Saved as revision ${record.revision}.`
    if (copy) emit('saved-copy', record)
    else emit('saved', record)
  } catch (caught) {
    saveError.value = asError(caught)
  } finally {
    saving.value = false
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (JSON.stringify(value) !== JSON.stringify(spec.value)) {
      spec.value = cloneSpec(value)
    }
  },
  { deep: true },
)

watch(
  spec,
  () => {
    emit('update:modelValue', cloneSpec(spec.value))
    scheduleValidation()
  },
  { deep: true },
)

watch(
  () => filterKindChoices.value,
  (choices) => {
    if (!choices.includes(newFilterKind.value)) newFilterKind.value = choices[0] ?? ''
  },
)

watch(
  () => props.savedRecord,
  (record) => {
    if (record === null) previewMode.value = 'structural'
  },
)

watch(game, () => {
  selectedTool.value = ''
  newComponentType.value = ''
  newFilterKind.value = ''
  void loadCatalog()
})

onMounted(() => {
  void loadCatalog()
})
</script>

<template>
  <div class="flex flex-col gap-4" data-testid="visual-workspace-builder">
    <Card>
      <CardHeader>
        <CardTitle>Visual workspace builder</CardTitle>
        <CardDescription>
          Build without AI from registered components, metrics, filters, and layout controls. Server-side
          validation remains authoritative.
        </CardDescription>
      </CardHeader>
      <CardContent class="flex flex-col gap-4">
        <div v-if="mode === 'builder'" class="flex flex-wrap items-end gap-2">
          <Button variant="outline" size="sm" data-testid="builder-blank" @click="startBlank">
            Blank workspace
          </Button>
          <div class="flex flex-col gap-1">
            <Label for="builder-template">Start from predefined</Label>
            <select
              id="builder-template"
              v-model="selectedTool"
              class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm"
              data-testid="builder-template"
              @change="startFromTool(selectedTool)"
            >
              <option value="" disabled>Select a predefined workspace</option>
              <option v-for="tool in tools" :key="tool.tool_id" :value="tool.tool_id">
                {{ tool.spec.workspace.title }}
              </option>
            </select>
          </div>
          <Button
            v-if="allowSave"
            variant="outline"
            size="sm"
            :disabled="!canSave"
            data-testid="builder-save-copy"
            @click="save(true)"
          >
            Save as reusable copy
          </Button>
          <Button
            v-if="allowSave"
            size="sm"
            :disabled="!canSave"
            data-testid="builder-save"
            @click="save(false)"
          >
            {{ saving ? 'Saving…' : savedRecord ? 'Save revision' : 'Save workspace' }}
          </Button>
        </div>
        <div class="grid gap-3 md:grid-cols-2">
          <div class="flex flex-col gap-1">
            <Label for="builder-title">Title</Label>
            <Input id="builder-title" v-model="spec.workspace.title" maxlength="120" data-testid="builder-title" />
          </div>
          <div class="flex flex-col gap-1">
            <Label for="builder-description">Description</Label>
            <Textarea
              id="builder-description"
              v-model="spec.workspace.description"
              rows="2"
              maxlength="1000"
              data-testid="builder-description"
            />
          </div>
        </div>
        <div class="flex flex-wrap gap-3">
          <div class="flex flex-col gap-1">
            <Label for="builder-columns">Columns</Label>
            <Input
              id="builder-columns"
              :model-value="spec.layout.columns"
              type="number"
              min="1"
              max="24"
              class="w-24"
              data-testid="builder-columns"
              @update:model-value="spec.layout.columns = Number($event)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <Label for="builder-row-height">Row height</Label>
            <Input
              id="builder-row-height"
              :model-value="spec.layout.row_height"
              type="number"
              min="8"
              max="200"
              class="w-28"
              data-testid="builder-row-height"
              @update:model-value="spec.layout.row_height = Number($event)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <Label for="builder-gap">Gap</Label>
            <Input
              id="builder-gap"
              :model-value="spec.layout.gap"
              type="number"
              min="0"
              max="64"
              class="w-24"
              data-testid="builder-gap"
              @update:model-value="spec.layout.gap = Number($event)"
            />
          </div>
          <p class="self-end text-xs text-text-secondary">Game: {{ gameNames[game] ?? game }}</p>
        </div>
        <p v-if="message" role="status" class="text-sm text-success" data-testid="builder-message">
          {{ message }}
        </p>
        <ErrorState v-if="saveError" title="The workspace was not saved" :error="saveError" />
      </CardContent>
    </Card>

    <div class="grid gap-4 xl:grid-cols-[minmax(0,1fr)_24rem]">
      <div class="flex flex-col gap-4">
        <Card class="game-texture">
          <CardHeader>
            <CardTitle>Component palette</CardTitle>
            <CardDescription>
              Add, duplicate, remove, and configure registered components. Drag cards to arrange the canvas.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-3">
            <p v-if="spec.components.length === 0" class="text-sm text-text-secondary" data-testid="builder-empty">
              This workspace is blank. Add a registered component to begin.
            </p>
            <ul class="flex flex-col gap-2" data-testid="builder-component-list">
              <li
                v-for="(component, index) in spec.components"
                :key="component.instance_id"
                draggable="true"
                class="rounded-md border p-3"
                :class="selectedIndex === index ? 'border-brand bg-elevated' : 'bg-surface'"
                :data-testid="`builder-component-${component.instance_id}`"
                @dragstart="onDragStart($event, index)"
                @dragover.prevent
                @drop="onDrop($event, index)"
              >
                <div class="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    class="cursor-grab rounded border px-2 py-1 text-xs"
                    :aria-label="`Drag ${component.instance_id}`"
                  >
                    Drag
                  </button>
                  <div class="min-w-0 flex-1">
                    <p class="font-medium">{{ component.instance_id }}</p>
                    <p class="text-xs text-text-secondary">
                      {{ component.component_id }} · {{ component.metric_id ?? 'rules component' }}
                    </p>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    :aria-label="`Move ${component.instance_id} up`"
                    data-testid="builder-move-up"
                    @click="swapPlacements(index, index - 1)"
                  >
                    ↑
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    :aria-label="`Move ${component.instance_id} down`"
                    data-testid="builder-move-down"
                    @click="swapPlacements(index, index + 1)"
                  >
                    ↓
                  </Button>
                  <Button variant="outline" size="sm" data-testid="builder-configure" @click="selectComponent(index)">
                    Configure
                  </Button>
                  <Button variant="outline" size="sm" data-testid="builder-duplicate" @click="duplicateComponent(index)">
                    Duplicate
                  </Button>
                  <Button variant="ghost" size="sm" data-testid="builder-remove" @click="removeComponent(index)">
                    Remove
                  </Button>
                </div>

                <div v-if="selectedIndex === index" class="mt-4 flex flex-col gap-4 border-t pt-4">
                  <div class="grid gap-3 sm:grid-cols-2">
                    <div class="flex flex-col gap-1">
                      <Label :for="`component-type-${index}`">Component type</Label>
                      <select
                        :id="`component-type-${index}`"
                        class="h-9 rounded-md border bg-transparent px-2 text-sm"
                        :value="component.component_id"
                        data-testid="builder-component-type"
                        @change="changeComponentType(index, ($event.target as HTMLSelectElement).value)"
                      >
                        <option
                          v-for="entry in availableComponentEntries"
                          :key="entry.component_id"
                          :value="entry.component_id"
                        >
                          {{ entry.name }}
                        </option>
                      </select>
                    </div>
                    <div class="flex flex-col gap-1">
                      <Label :for="`component-metric-${index}`">Analytical metric</Label>
                      <select
                        :id="`component-metric-${index}`"
                        class="h-9 rounded-md border bg-transparent px-2 text-sm"
                        :value="component.metric_id ?? ''"
                        :disabled="selectedComponentEntry?.metric_mode === 'none'"
                        data-testid="builder-component-metric"
                        @change="changeMetric(index, ($event.target as HTMLSelectElement).value)"
                      >
                        <option v-if="selectedComponentEntry?.metric_mode === 'none'" value="">
                          No metric (rules component)
                        </option>
                        <option
                          v-for="metric in metricsForComponent(component.component_id, metrics, game, dataMode)"
                          :key="metric.metric_id"
                          :value="metric.metric_id"
                        >
                          {{ metric.name }}
                        </option>
                      </select>
                    </div>
                  </div>

                  <ParameterEditor
                    v-if="selectedComponentEntry"
                    :schema="selectedComponentEntry.parameter_schema"
                    :model-value="component.parameters"
                    @update:model-value="updateParameters(index, $event)"
                  />

                  <fieldset class="flex flex-col gap-2 rounded-md border p-3">
                    <legend class="px-1 text-sm font-medium">Position and size</legend>
                    <div class="flex flex-wrap items-end gap-2">
                      <label class="flex flex-col gap-1 text-xs">
                        X
                        <Input
                          type="number"
                          :model-value="component.position.x"
                          min="0"
                          max="23"
                          class="w-20"
                          data-testid="builder-position-x"
                          @change="updatePosition(index, { x: Number(($event.target as HTMLInputElement).value) })"
                        />
                      </label>
                      <label class="flex flex-col gap-1 text-xs">
                        Y
                        <Input
                          type="number"
                          :model-value="component.position.y"
                          min="0"
                          max="199"
                          class="w-20"
                          data-testid="builder-position-y"
                          @change="updatePosition(index, { y: Number(($event.target as HTMLInputElement).value) })"
                        />
                      </label>
                      <label class="flex flex-col gap-1 text-xs">
                        Width
                        <Input
                          type="number"
                          :model-value="component.position.w"
                          min="1"
                          max="24"
                          class="w-20"
                          data-testid="builder-position-w"
                          @change="updatePosition(index, { w: Number(($event.target as HTMLInputElement).value) })"
                        />
                      </label>
                      <label class="flex flex-col gap-1 text-xs">
                        Height
                        <Input
                          type="number"
                          :model-value="component.position.h"
                          min="1"
                          max="100"
                          class="w-20"
                          data-testid="builder-position-h"
                          @change="updatePosition(index, { h: Number(($event.target as HTMLInputElement).value) })"
                        />
                      </label>
                    </div>
                    <div class="flex flex-wrap gap-1">
                      <Button variant="outline" size="sm" :aria-label="`Move ${component.instance_id} left`" @click="moveComponent(index, -1, 0)">←</Button>
                      <Button variant="outline" size="sm" :aria-label="`Move ${component.instance_id} right`" @click="moveComponent(index, 1, 0)">→</Button>
                      <Button variant="outline" size="sm" :aria-label="`Move ${component.instance_id} up one row`" @click="moveComponent(index, 0, -1)">↑</Button>
                      <Button variant="outline" size="sm" :aria-label="`Move ${component.instance_id} down one row`" @click="moveComponent(index, 0, 1)">↓</Button>
                      <Button variant="outline" size="sm" :aria-label="`Make ${component.instance_id} narrower`" @click="resizeComponent(index, -1, 0)">Narrower</Button>
                      <Button variant="outline" size="sm" :aria-label="`Make ${component.instance_id} wider`" @click="resizeComponent(index, 1, 0)">Wider</Button>
                      <Button variant="outline" size="sm" :aria-label="`Make ${component.instance_id} shorter`" @click="resizeComponent(index, 0, -1)">Shorter</Button>
                      <Button variant="outline" size="sm" :aria-label="`Make ${component.instance_id} taller`" @click="resizeComponent(index, 0, 1)">Taller</Button>
                    </div>
                  </fieldset>

                  <fieldset class="flex flex-col gap-2 rounded-md border p-3">
                    <legend class="px-1 text-sm font-medium">Evidence settings</legend>
                    <label class="flex items-center gap-2 text-sm">
                      <input v-model="component.evidence_policy.required" type="checkbox" />
                      Evidence required for this component
                    </label>
                    <div class="flex flex-wrap gap-3">
                      <label
                        v-for="classification in selectedComponentEntry?.evidence_classifications ?? []"
                        :key="classification"
                        class="flex items-center gap-1 text-xs"
                      >
                        <input
                          type="checkbox"
                          :checked="component.evidence_policy.allowed_classifications.includes(classification)"
                          @change="toggleClassification(index, classification, $event)"
                        />
                        {{ classification }}
                      </label>
                    </div>
                  </fieldset>
                </div>
              </li>
            </ul>

            <div class="flex flex-wrap items-end gap-2">
              <div class="flex flex-col gap-1">
                <Label for="builder-add-type">Component</Label>
                <select
                  id="builder-add-type"
                  v-model="newComponentType"
                  class="h-9 min-w-56 rounded-md border bg-transparent px-2 text-sm"
                  data-testid="builder-add-component-type"
                >
                  <option
                    v-for="entry in availableComponentEntries"
                    :key="entry.component_id"
                    :value="entry.component_id"
                  >
                    {{ entry.name }}
                  </option>
                </select>
              </div>
              <Button variant="outline" size="sm" data-testid="builder-add-component" @click="addComponent">
                Add component
              </Button>
            </div>
            <p v-if="layoutError" role="alert" class="text-xs text-error" data-testid="builder-layout-error">
              {{ layoutError }}
            </p>
          </CardContent>
        </Card>

        <Card class="overflow-hidden border-brand/30">
          <CardHeader>
            <CardTitle>Visual layout</CardTitle>
            <CardDescription>
              Drag cards to swap positions, or use the keyboard-accessible move and resize controls.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div class="grid min-h-40 rounded-md border bg-surface p-2" :style="gridStyle" data-testid="builder-layout-grid">
              <button
                v-for="(component, index) in spec.components"
                :key="component.instance_id"
                type="button"
                draggable="true"
                class="min-h-0 overflow-hidden rounded-lg border bg-elevated/90 p-2 text-left text-xs shadow-sm transition-colors hover:border-brand"
                :class="selectedIndex === index ? 'border-brand' : ''"
                :style="{
                  gridColumn: `${component.position.x + 1} / span ${component.position.w}`,
                  gridRow: `${component.position.y + 1} / span ${component.position.h}`,
                }"
                :data-testid="`builder-layout-${component.instance_id}`"
                @click="selectComponent(index)"
                @dragstart="onDragStart($event, index)"
                @dragover.prevent
                @drop="onDrop($event, index)"
              >
                {{ component.instance_id }}
              </button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Shared filters</CardTitle>
            <CardDescription>
              Add registered filters, set defaults, and scope them to compatible components.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-3">
            <p v-if="spec.shared_filters.length === 0" class="text-sm text-text-secondary">
              No shared filters. Add one below.
            </p>
            <div
              v-for="(filter, index) in spec.shared_filters"
              :key="filter.filter_id"
              class="flex flex-col gap-2 rounded-md border p-3"
              :data-testid="`builder-filter-${filter.filter_id}`"
            >
              <div class="flex flex-wrap items-end gap-2">
                <div class="flex flex-col gap-1">
                  <Label :for="`filter-label-${filter.filter_id}`">Label</Label>
                  <Input
                    :id="`filter-label-${filter.filter_id}`"
                    v-model="filter.label"
                    maxlength="60"
                    class="w-44"
                    data-testid="builder-filter-label"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <Label :for="`filter-kind-${filter.filter_id}`">Kind</Label>
                  <Input
                    :id="`filter-kind-${filter.filter_id}`"
                    :model-value="filter.kind"
                    disabled
                    class="w-40"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <Label :for="`filter-default-${filter.filter_id}`">Default</Label>
                  <select
                    :id="`filter-default-${filter.filter_id}`"
                    class="h-9 min-w-44 rounded-md border bg-transparent px-2 text-sm"
                    :value="filter.default ?? ''"
                    data-testid="builder-filter-default"
                    @change="filter.default = ($event.target as HTMLSelectElement).value || null"
                  >
                    <option value="">All</option>
                    <option
                      v-for="option in sharedFilterDefaultOptions(filter, filterOptions)"
                      :key="option.value"
                      :value="option.value"
                    >
                      {{ option.label }}
                    </option>
                  </select>
                </div>
                <Button variant="ghost" size="sm" data-testid="builder-remove-filter" @click="removeFilter(index)">
                  Remove
                </Button>
              </div>
              <fieldset class="flex flex-wrap gap-3">
                <legend class="text-xs text-text-secondary">Component scope</legend>
                <label
                  v-for="component in spec.components"
                  :key="component.instance_id"
                  class="flex items-center gap-1 text-xs"
                >
                  <input
                    type="checkbox"
                    :checked="filter.component_scope.includes(component.instance_id)"
                    :disabled="!compatibleFilterKinds(component, catalog, metrics).includes(filter.kind)"
                    @change="toggleFilterScope(index, component.instance_id, $event)"
                  />
                  {{ component.instance_id }}
                </label>
              </fieldset>
            </div>
            <div class="flex flex-wrap items-end gap-2">
              <div class="flex flex-col gap-1">
                <Label for="builder-filter-kind">Filter</Label>
                <select
                  id="builder-filter-kind"
                  v-model="newFilterKind"
                  class="h-9 min-w-48 rounded-md border bg-transparent px-2 text-sm"
                  data-testid="builder-filter-kind"
                >
                  <option v-for="kind in filterKindChoices" :key="kind" :value="kind">
                    {{ filterLabel(kind) }}
                  </option>
                </select>
              </div>
              <Button variant="outline" size="sm" data-testid="builder-add-filter" @click="addFilter">
                Add filter
              </Button>
              <Button variant="ghost" size="sm" data-testid="builder-reset-filters" @click="resetFilterDefaults">
                Reset defaults
              </Button>
            </div>
            <p v-if="filterError" role="alert" class="text-xs text-error">{{ filterError }}</p>
          </CardContent>
        </Card>

        <Card v-if="showAdvanced">
          <CardHeader>
            <CardTitle>Advanced JSON</CardTitle>
            <CardDescription>Inspection and power-user editing; ordinary configuration is above.</CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-2">
            <Button variant="outline" size="sm" class="self-start" data-testid="builder-json-open" @click="openJson">
              {{ jsonOpen ? 'Refresh JSON' : 'Inspect JSON' }}
            </Button>
            <template v-if="jsonOpen">
              <Textarea v-model="jsonText" rows="14" class="font-mono text-xs" data-testid="builder-json-editor" />
              <div class="flex gap-2">
                <Button variant="outline" size="sm" data-testid="builder-json-apply" @click="applyJson">
                  Apply JSON
                </Button>
                <Button variant="ghost" size="sm" @click="jsonOpen = false">Close</Button>
              </div>
              <p v-if="jsonError" role="alert" class="text-xs text-error">{{ jsonError }}</p>
            </template>
          </CardContent>
        </Card>
      </div>

      <div class="flex flex-col gap-4">
        <Card v-if="showValidation">
          <CardHeader>
            <CardTitle>Validation findings</CardTitle>
            <CardDescription>Server-side validation is authoritative.</CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-2" data-testid="builder-validation">
            <template v-if="spec.components.length === 0">
              <StatusIndicator tone="neutral" label="Drafting: add a component to validate" />
              <p class="text-xs text-text-secondary">
                Add at least one component from the palette or choose a predefined template above.
              </p>
            </template>
            <LoadingState v-else-if="validation === null && validationError === null" label="Validating workspace" />
            <ErrorState v-else-if="validationError" title="Validation could not run" :error="validationError" />
            <template v-else-if="validation">
              <StatusIndicator
                :tone="validation.status === 'invalid' ? 'error' : validation.status === 'ready' ? 'success' : 'warning'"
                :label="`Workspace: ${validation.status}`"
              />
              <p class="text-xs text-text-secondary">
                {{ spec.components.length }} components · {{ spec.shared_filters.length }} filters
              </p>
              <ul v-if="validation.issues.length" class="flex flex-col gap-1 text-xs">
                <li v-for="issue in validation.issues" :key="`${issue.code}:${issue.field_path}`">
                  <span class="font-mono">{{ issue.field_path ?? 'spec' }}</span> — {{ issue.message }}
                </li>
              </ul>
              <p v-else class="text-xs text-success">No structural or compatibility findings.</p>
            </template>
          </CardContent>
        </Card>

        <Card v-if="showPreview">
          <CardHeader>
            <CardTitle>Preview</CardTitle>
            <CardDescription>
              Structural preview uses the shared renderer. Calculated preview runs saved revisions only.
            </CardDescription>
          </CardHeader>
          <CardContent class="flex flex-col gap-3">
            <div role="tablist" aria-label="Preview mode" class="flex gap-2">
              <Button
                role="tab"
                size="sm"
                :variant="previewMode === 'structural' ? 'secondary' : 'ghost'"
                :aria-selected="previewMode === 'structural'"
                data-testid="builder-preview-structural"
                @click="previewMode = 'structural'"
              >
                Structural
              </Button>
              <Button
                role="tab"
                size="sm"
                :variant="previewMode === 'calculated' ? 'secondary' : 'ghost'"
                :aria-selected="previewMode === 'calculated'"
                :disabled="!hasCalculatedPreview"
                data-testid="builder-preview-calculated"
                @click="previewMode = 'calculated'"
              >
                Calculated
              </Button>
            </div>
            <p
              v-if="previewMode === 'structural'"
              class="rounded-md border border-warning/50 bg-warning/10 p-2 text-xs"
              data-testid="builder-structural-notice"
            >
              Structural preview only — not calculated results. Save through the normal workspace flow to
              execute the registered metrics.
            </p>
            <template v-else-if="savedRecord">
              <p class="rounded-md border p-2 text-xs" data-testid="builder-calculated-notice">
                Calculated preview runs saved revision {{ savedRecord.revision }} through the normal query
                authorization path. Unsaved edits are not included.
              </p>
              <ContextFilterBar
                :filters="savedRecord.spec.shared_filters"
                :options="filterOptions"
                :values="queries.values.value"
                :disabled="queries.executable.value.length === 0"
                @change="(filterId, value) => queries.setFilter(filterId, value)"
                @reset="queries.reset"
              />
              <WorkspaceCanvas
                :spec="savedRecord.spec"
                :validation="savedRecord.validation"
                :catalog="catalog"
                :queries="queries.states.value"
                :workspace-id="savedRecord.id"
              />
            </template>
            <p
              v-if="previewMode === 'structural' && spec.components.length === 0"
              class="rounded-md border border-dashed p-4 text-xs text-text-secondary"
              data-testid="builder-empty-preview"
            >
              No components yet. Add a component from the palette or pick a predefined workspace above to preview the layout.
            </p>
            <WorkspaceCanvas
              v-else-if="previewMode === 'structural' && validation"
              :spec="spec"
              :validation="validation"
              :catalog="catalog"
              structural-preview
            />
            <LoadingState v-else-if="previewMode === 'structural'" label="Preparing structural preview" />
          </CardContent>
        </Card>
      </div>
    </div>
  </div>
</template>
