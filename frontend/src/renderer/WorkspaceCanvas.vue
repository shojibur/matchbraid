<script setup lang="ts">
import { computed } from 'vue'

import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { ComponentEntry, DraftScenario, ValidationIssue, WorkspaceSpec, WorkspaceValidation } from '@/api/client'
import type { FindingCapture } from '@/findings/findingCapture'
import ErrorState from '@/components/ErrorState.vue'

import ComponentContainer from './ComponentContainer.vue'
import { type ContainerState, defaultRenderers, type RendererRegistry, resolveRenderer } from './registry'

const props = withDefaults(
  defineProps<{
    spec: WorkspaceSpec
    validation: WorkspaceValidation
    catalog: ComponentEntry[]
    renderers?: RendererRegistry
    queries?: Record<string, QueryState>
    scenario?: DraftScenario | null
    structuralPreview?: boolean
    workspaceId?: string
  }>(),
  {
    renderers: () => defaultRenderers,
    queries: () => ({}),
    scenario: null,
    structuralPreview: false,
    workspaceId: '',
  },
)
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'scenario-updated': [scenario: DraftScenario]
  'save-finding': [capture: FindingCapture]
}>()

// The canvas renders only what the backend validated. An invalid spec is never partially drawn.
const isInvalid = computed(() => props.validation.status === 'invalid')
const workspaceAllowsExecution = computed(() => ['ready', 'partial'].includes(props.validation.status))

const cells = computed(() =>
  props.spec.components.map((instance, index) => {
    const backendState = props.validation.components.find((item) => item.instance_id === instance.instance_id)
    const renderer = resolveRenderer(instance.component_id, props.renderers)
    const executionAuthorized =
      workspaceAllowsExecution.value && backendState?.status === 'available' && backendState.executable
    let state: ContainerState = backendState?.status === 'available' && !executionAuthorized
      ? 'blocked_by_policy'
      : executionAuthorized
        ? 'available'
        : 'unavailable'
    if (state === 'available' && !renderer) state = 'renderer_missing'
    const prefix = `components[${index}]`
    const issues: ValidationIssue[] = props.validation.issues.filter(
      (issue) => issue.field_path?.startsWith(prefix) ?? false,
    )
    return {
      instance,
      renderer,
      state,
      issues,
      title: props.catalog.find((entry) => entry.component_id === instance.component_id)?.name ?? instance.component_id,
      style: {
        gridColumn: `${instance.position.x + 1} / span ${instance.position.w}`,
        gridRow: `${instance.position.y + 1} / span ${instance.position.h}`,
      },
    }
  }),
)

const gridStyle = computed(() => ({
  gridTemplateColumns: `repeat(${props.spec.layout.columns}, minmax(0, 1fr))`,
  gridAutoRows: `minmax(${props.spec.layout.row_height}px, auto)`,
  gap: `${props.spec.layout.gap}px`,
}))
</script>

<template>
  <ErrorState v-if="isInvalid" title="This workspace specification is invalid and cannot be rendered.">
    <ul class="list-disc pl-5 text-xs text-text-secondary">
      <li v-for="issue in validation.issues" :key="`${issue.code}:${issue.field_path}`">
        <span class="font-mono">{{ issue.field_path ?? 'spec' }}</span> — {{ issue.message }}
      </li>
    </ul>
  </ErrorState>
  <div v-else class="workspace-canvas-grid grid" :style="gridStyle" data-testid="workspace-canvas">
    <div v-for="cell in cells" :key="cell.instance.instance_id" :style="cell.style" class="min-h-0">
      <ComponentContainer
        :title="cell.title"
        :instance-id="cell.instance.instance_id"
        :component-id="cell.instance.component_id"
        :state="cell.state"
        :issues="cell.issues"
        :scenario="scenario"
        :structural-preview="structuralPreview"
      >
        <template #default="{ scenario: slotScenario }">
          <component
            :is="cell.renderer"
            v-if="cell.renderer"
            :instance="cell.instance"
            :state="queries[cell.instance.instance_id]"
            :scenario="slotScenario"
            :workspace-id="workspaceId"
            @inspect-evidence="emit('inspect-evidence', $event)"
            @scenario-updated="emit('scenario-updated', $event)"
            @save-finding="emit('save-finding', $event)"
          />
        </template>
      </ComponentContainer>
    </div>
  </div>
</template>
