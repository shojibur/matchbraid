<script setup lang="ts">
import { computed } from 'vue'

import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { QueryResult } from '@/api/client'
import QueryStateView from '@/components/analytics/QueryStateView.vue'

type MapResult = Extract<QueryResult['result'], { kind: 'val.map.outcome-counts' }>

const props = defineProps<{ instance: { instance_id: string }; state?: QueryState }>()
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'save-finding': [capture: unknown]
}>()

const rows = computed(() => {
  if (props.state?.status !== 'ready' || props.state.result.result.kind !== 'val.map.outcome-counts') return []
  return (props.state.result.result as MapResult).rows
})
const maximum = computed(() => Math.max(1, ...rows.value.map((row) => row.game_count)))

function percent(value: number): string {
  return `${(value * 100).toFixed(1)}%`
}
</script>

<template>
  <QueryStateView
    :instance-id="instance.instance_id"
    :state="state"
    @inspect-evidence="emit('inspect-evidence', $event)"
    @save-finding="emit('save-finding', $event)"
  >
    <template #default="{ result }">
      <figure class="flex flex-col gap-2" data-testid="comparison-chart" :data-result-kind="result.result.kind">
        <figcaption class="text-xs text-text-secondary">
          Map games by team and recorded starting side. Win rate = wins ÷ games in the row.
        </figcaption>
        <ol class="flex flex-col gap-2">
          <li
            v-for="row in (result.result as MapResult).rows"
            :key="`${row.map_id}:${row.team_id}:${row.side}`"
            class="grid grid-cols-[minmax(9rem,16rem)_1fr] items-center gap-2 text-xs"
          >
            <span class="min-w-0 break-words" :title="`${row.map_name} · ${row.team_name} · ${row.side}`">
              {{ row.map_name }} · {{ row.team_name }} · {{ row.side === 'unknown' ? 'Unresolved' : row.side }}
            </span>
            <span class="flex flex-wrap items-center gap-2">
              <span
                class="h-2.5 rounded-sm bg-brand"
                :style="{ width: `${(row.game_count / maximum) * 100}%` }"
                aria-hidden="true"
              />
              <span class="shrink-0 font-mono">
                {{ row.wins }}–{{ row.losses }} · {{ percent(row.win_rate) }} · {{ row.game_count }} games
              </span>
            </span>
          </li>
        </ol>
      </figure>
    </template>
  </QueryStateView>
</template>
