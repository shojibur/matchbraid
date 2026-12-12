<script setup lang="ts">
import type { ChampionCount, QueryResult, TeamChampionUsageRow } from '@/api/client'
import type { FindingCapture } from '@/findings/findingCapture'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { ComponentInstance } from '@/renderer/registry'

import QueryStateView from './QueryStateView.vue'

/** Tabular view of the same registered metric contract the chart consumes, for either result kind. */
defineProps<{ instance: ComponentInstance; state?: QueryState; workspaceId?: string }>()
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'save-finding': [capture: FindingCapture]
}>()

type DraftResult = Extract<QueryResult['result'], { kind: 'lol.draft.observed-counts' }>
type UsageResult = Extract<QueryResult['result'], { kind: 'lol.metadata.observed-champion-usage' }>
type Series = DraftResult['series'][number]

function draftResult(result: QueryResult): DraftResult {
  return result.result as DraftResult
}

function usageResult(result: QueryResult): UsageResult {
  return result.result as UsageResult
}

function dataModeLabel(result: QueryResult): string {
  return result.synthetic ? 'synthetic data' : `data mode: ${result.data_mode}`
}

function rowKey(row: ChampionCount | TeamChampionUsageRow): string {
  return 'team_id' in row ? `${row.team_id}:${row.champion_id}` : row.champion_id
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
      <table
        v-if="result.result.kind === 'lol.draft.observed-counts'"
        class="w-full text-left text-sm"
        data-testid="data-table"
        data-result-kind="lol.draft.observed-counts"
      >
        <caption class="pb-2 text-left text-text-secondary">
          Observed counts per champion ({{ dataModeLabel(result) }})
        </caption>
        <thead class="border-b text-text-secondary">
          <tr>
            <th scope="col" class="py-1 pr-2 font-medium">Champion</th>
            <th v-if="draftResult(result).series.includes('pick' as Series)" scope="col" class="py-1 pr-2 text-right font-medium">
              Picks
            </th>
            <th v-if="draftResult(result).series.includes('ban' as Series)" scope="col" class="py-1 text-right font-medium">
              Bans
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in draftResult(result).rows"
            :key="rowKey(row)"
            class="border-b border-border/50"
            :data-champion-id="row.champion_id"
          >
            <th scope="row" class="min-w-0 break-words py-1.5 pr-2 font-normal">{{ row.champion_name }}</th>
            <td
              v-if="draftResult(result).series.includes('pick' as Series)"
              class="py-1.5 pr-2 text-right font-mono"
              data-column="pick"
            >
              {{ row.pick_count }}
            </td>
            <td v-if="draftResult(result).series.includes('ban' as Series)" class="py-1.5 text-right font-mono" data-column="ban">
              {{ row.ban_count }}
            </td>
          </tr>
        </tbody>
      </table>
      <table
        v-else
        class="w-full text-left text-sm"
        data-testid="data-table"
        data-result-kind="lol.metadata.observed-champion-usage"
      >
        <caption class="pb-2 text-left text-text-secondary">
          Observed champion usage by team ({{ dataModeLabel(result) }})
        </caption>
        <thead class="border-b text-text-secondary">
          <tr>
            <th scope="col" class="py-1 pr-2 font-medium">Team</th>
            <th scope="col" class="py-1 pr-2 font-medium">Champion</th>
            <th scope="col" class="py-1 text-right font-medium">Observed games</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in usageResult(result).rows"
            :key="rowKey(row)"
            class="border-b border-border/50"
            :data-team-id="row.team_id"
            :data-champion-id="row.champion_id"
          >
            <th scope="row" class="min-w-0 break-words py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
            <td class="min-w-0 break-words py-1.5 pr-2">{{ row.champion_name }}</td>
            <td class="py-1.5 text-right font-mono" data-column="observed_game">{{ row.observed_game_count }}</td>
          </tr>
        </tbody>
      </table>
    </template>
  </QueryStateView>
</template>
