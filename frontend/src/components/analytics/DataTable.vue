<script setup lang="ts">
import type { QueryResult } from '@/api/client'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { ComponentInstance } from '@/renderer/registry'

import QueryStateView from './QueryStateView.vue'

/** Tabular view of the same registered metric contract the chart consumes. */
defineProps<{ instance: ComponentInstance; state?: QueryState }>()
const emit = defineEmits<{ 'inspect-evidence': [reference: string] }>()

type Series = QueryResult['result']['series'][number]
</script>

<template>
  <QueryStateView :instance-id="instance.instance_id" :state="state" @inspect-evidence="emit('inspect-evidence', $event)">
    <template #default="{ result }">
      <table class="w-full text-left text-xs" data-testid="data-table">
        <caption class="pb-2 text-left text-text-secondary">
          Observed counts per champion (synthetic data)
        </caption>
        <thead class="border-b text-text-secondary">
          <tr>
            <th scope="col" class="py-1 pr-2 font-medium">Champion</th>
            <th v-if="result.result.series.includes('pick' as Series)" scope="col" class="py-1 pr-2 text-right font-medium">
              Picks
            </th>
            <th v-if="result.result.series.includes('ban' as Series)" scope="col" class="py-1 text-right font-medium">
              Bans
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in result.result.rows" :key="row.champion_id" class="border-b border-border/50" :data-champion-id="row.champion_id">
            <th scope="row" class="py-1 pr-2 font-normal">{{ row.champion_name }}</th>
            <td v-if="result.result.series.includes('pick' as Series)" class="py-1 pr-2 text-right font-mono" data-column="pick">
              {{ row.pick_count }}
            </td>
            <td v-if="result.result.series.includes('ban' as Series)" class="py-1 text-right font-mono" data-column="ban">
              {{ row.ban_count }}
            </td>
          </tr>
        </tbody>
      </table>
    </template>
  </QueryStateView>
</template>
