<script setup lang="ts">
import type { FilterOption, SharedFilter } from '@/api/client'
import type { FilterValues } from '@/analytics/useWorkspaceQueries'
import { Button } from '@/components/ui/button'
import AgentIdentity from '@/components/AgentIdentity.vue'

/** Shared workspace filters. Options come from the backend dataset; nothing is hardcoded here. */
defineProps<{
  filters: SharedFilter[]
  options: Record<string, FilterOption[]>
  values: FilterValues
  disabled?: boolean
}>()
const emit = defineEmits<{ change: [filterId: string, value: string | null]; reset: [] }>()

function onChange(filterId: string, event: Event): void {
  const value = (event.target as HTMLSelectElement).value
  emit('change', filterId, value === '' ? null : value)
}
</script>

<template>
  <div class="flex flex-wrap items-end gap-3 rounded-lg border bg-surface p-3" role="group" aria-label="Workspace filters" data-testid="context-filter-bar">
    <div v-for="item in filters" :key="item.filter_id" class="flex flex-col gap-1">
      <label :for="`filter-${item.filter_id}`" class="text-xs font-medium text-text-secondary">{{ item.label }}</label>
      <div class="flex items-center gap-2">
        <select
          :id="`filter-${item.filter_id}`"
          class="h-9 min-w-44 rounded-md border bg-transparent px-3 text-sm disabled:opacity-60"
          :value="values[item.filter_id] ?? ''"
          :disabled="disabled || !(options[item.kind]?.length)"
          :data-testid="`filter-${item.filter_id}`"
          @change="onChange(item.filter_id, $event)"
        >
          <option value="" class="bg-elevated">All</option>
          <option v-for="option in options[item.kind] ?? []" :key="option.value" :value="option.value" class="bg-elevated">
            {{ option.label }}
          </option>
        </select>
        <AgentIdentity
          v-if="(item.kind === 'agent' || item.kind === 'comparison_agent') && values[item.filter_id]"
          :agent-id="values[item.filter_id] ?? ''"
          :name="options[item.kind]?.find((option) => option.value === values[item.filter_id])?.label ?? ''"
        />
      </div>
    </div>
    <Button variant="ghost" size="sm" :disabled="disabled" data-testid="reset-filters" @click="emit('reset')">
      Reset filters
    </Button>
  </div>
</template>
