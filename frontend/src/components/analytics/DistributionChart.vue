<script setup lang="ts">
import { computed } from 'vue'

import type { ChampionCount, QueryResult } from '@/api/client'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { ComponentInstance } from '@/renderer/registry'

import QueryStateView from './QueryStateView.vue'

/**
 * Horizontal bar distribution of a registered count metric. Every value comes from the backend
 * result; bars carry visible text values, so the chart never relies on bar length or color alone.
 */
const props = defineProps<{ instance: ComponentInstance; state?: QueryState }>()
const emit = defineEmits<{ 'inspect-evidence': [reference: string] }>()

type Series = QueryResult['result']['series'][number]
const seriesLabels: Record<Series, string> = { pick: 'Picks', ban: 'Bans' }
const seriesClass: Record<Series, string> = { pick: 'bg-brand', ban: 'bg-info' }

function value(row: ChampionCount, series: Series): number {
  return series === 'pick' ? row.pick_count : row.ban_count
}

const titleId = computed(() => `chart-title-${props.instance.instance_id}`)

function maximum(result: QueryResult): number {
  return Math.max(1, ...result.result.rows.flatMap((row) => result.result.series.map((series) => value(row, series))))
}
</script>

<template>
  <QueryStateView :instance-id="instance.instance_id" :state="state" @inspect-evidence="emit('inspect-evidence', $event)">
    <template #default="{ result }">
      <figure class="flex flex-col gap-2" :aria-labelledby="titleId" data-testid="distribution-chart">
        <figcaption :id="titleId" class="text-xs text-text-secondary">
          Observed {{ result.result.series.map((series: Series) => seriesLabels[series].toLowerCase()).join(' and ') }}
          per champion in eligible synthetic games.
        </figcaption>
        <ul class="flex gap-3 text-xs text-text-secondary" aria-hidden="true">
          <li v-for="series in result.result.series" :key="series" class="flex items-center gap-1">
            <span class="inline-block size-2.5 rounded-sm" :class="seriesClass[series as Series]" />
            {{ seriesLabels[series as Series] }}
          </li>
        </ul>
        <ol class="flex flex-col gap-1.5">
          <li
            v-for="row in result.result.rows"
            :key="row.champion_id"
            class="grid grid-cols-[8rem_1fr] items-center gap-2 text-xs"
            :data-champion-id="row.champion_id"
          >
            <span class="truncate" :title="row.champion_name">{{ row.champion_name }}</span>
            <span class="flex flex-col gap-0.5">
              <span v-for="series in result.result.series" :key="series" class="flex items-center gap-2">
                <span
                  class="h-2.5 rounded-sm"
                  :class="seriesClass[series as Series]"
                  :style="{ width: `${(value(row, series as Series) / maximum(result)) * 100}%` }"
                  aria-hidden="true"
                />
                <span class="shrink-0 font-mono" :data-series="series">
                  {{ seriesLabels[series as Series] }} {{ value(row, series as Series) }}
                </span>
              </span>
            </span>
          </li>
        </ol>
      </figure>
    </template>
  </QueryStateView>
</template>
