<script setup lang="ts">
import { computed } from 'vue'

import type { DraftScenario, ValidationIssue } from '@/api/client'
import StatusIndicator from '@/components/StatusIndicator.vue'
import type { StatusPresentation } from '@/components/status'

import type { ContainerState } from './registry'

const props = defineProps<{
  title: string
  instanceId: string
  componentId: string
  state: ContainerState
  issues: ValidationIssue[]
  scenario?: DraftScenario | null
  structuralPreview?: boolean
}>()

const presentation = computed<StatusPresentation>(
  () =>
    ({
      available: { tone: 'success', label: 'Available' },
      unavailable: { tone: 'neutral', label: 'Unavailable' },
      blocked_by_policy: { tone: 'warning', label: 'Blocked by workspace policy' },
      renderer_missing: { tone: 'error', label: 'No registered renderer' },
    })[props.state] as StatusPresentation,
)
</script>

<template>
  <section
    class="flex h-full min-h-0 flex-col rounded-lg border bg-surface"
    :aria-label="title"
    :data-instance-id="instanceId"
    :data-state="state"
  >
    <header class="flex items-center justify-between gap-2 border-b px-3 py-2">
      <div class="min-w-0">
        <h3 class="truncate text-sm font-medium" :title="title">{{ title }}</h3>
        <p class="truncate font-mono text-xs text-text-secondary" :title="`${instanceId} · ${componentId}`">{{ instanceId }} · {{ componentId }}</p>
      </div>
      <StatusIndicator :tone="presentation.tone" :label="presentation.label" />
    </header>
    <div class="min-h-0 flex-1 overflow-auto p-3">
      <div v-if="structuralPreview" class="flex h-full flex-col gap-2 text-sm text-text-secondary">
        <p class="font-medium">Structural preview</p>
        <p>Save the workspace through the normal flow to run this component.</p>
      </div>
      <template v-else>
        <slot v-if="state === 'available'" :scenario="scenario" />
        <div v-else class="flex flex-col gap-2 text-sm text-text-secondary">
          <p v-if="state === 'renderer_missing'">
            The backend reports this component as available, but this frontend has no renderer for it.
          </p>
          <p v-else-if="state === 'blocked_by_policy'">
            This component is ready, but the workspace policy does not authorize its execution.
          </p>
          <p v-else>No data is shown because this component cannot run in the current data mode.</p>
          <ul v-if="issues.length" class="list-disc pl-5 text-xs">
            <li v-for="issue in issues" :key="`${issue.code}:${issue.field_path}:${issue.reference_id}`">
              {{ issue.message }}
              <span class="font-mono">({{ issue.reference_id ?? issue.code }})</span>
            </li>
          </ul>
        </div>
      </template>
    </div>
  </section>
</template>
