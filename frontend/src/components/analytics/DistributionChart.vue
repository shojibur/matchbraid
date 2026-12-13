<script setup lang="ts">
import { computed } from 'vue'

import type { ChampionCount, QueryResult, TeamChampionUsageRow } from '@/api/client'
import type { FindingCapture } from '@/findings/findingCapture'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { ComponentInstance } from '@/renderer/registry'

import QueryStateView from './QueryStateView.vue'

/**
 * Horizontal bar distribution of a registered metric. Every value comes from the backend result;
 * bars carry visible text values, so the chart never relies on bar length or color alone.
 */
const props = defineProps<{ instance: ComponentInstance; state?: QueryState; workspaceId?: string }>()
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'save-finding': [capture: FindingCapture]
}>()

type DraftResult = Extract<QueryResult['result'], { kind: 'lol.draft.observed-counts' }>
type UsageResult = Extract<QueryResult['result'], { kind: 'lol.metadata.observed-champion-usage' }>
type ScoutingChartResult = Extract<
  QueryResult['result'],
  | { kind: 'lol.player.champion-pool' }
  | { kind: 'lol.team.compositions' }
  | { kind: 'lol.opponent.performance' }
  | { kind: 'lol.side.performance' }
  | { kind: 'val.agent.composition' }
  | { kind: 'val.round.side-performance' }
>
type DraftSeries = DraftResult['series'][number]

const seriesLabels: Record<string, string> = { pick: 'Picks', ban: 'Bans', observed_game: 'Observed games' }
const seriesClass: Record<string, string> = { pick: 'bg-brand', ban: 'bg-info', observed_game: 'bg-brand' }

function draftResult(result: QueryResult): DraftResult {
  return result.result as DraftResult
}

function usageResult(result: QueryResult): UsageResult {
  return result.result as UsageResult
}

function dataModeLabel(result: QueryResult): string {
  return result.synthetic ? 'demonstration' : result.data_mode
}

function draftValue(row: ChampionCount, series: DraftSeries): number {
  return series === 'pick' ? row.pick_count : row.ban_count
}

function maximum(result: QueryResult): number {
  if (result.result.kind === 'lol.draft.observed-counts') {
    const draft = result.result
    return Math.max(1, ...draft.rows.flatMap((row) => draft.series.map((series) => draftValue(row, series))))
  }
  if (result.result.kind === 'lol.metadata.observed-champion-usage') {
    return Math.max(1, ...result.result.rows.map((row) => row.observed_game_count))
  }
  return Math.max(1, ...scoutingRows(result).map((row) => row.value))
}

function usageRowKey(row: TeamChampionUsageRow): string {
  return `${row.team_id}:${row.champion_id}`
}

function isScoutingChart(result: QueryResult): boolean {
  return (
    result.result.kind === 'lol.player.champion-pool' ||
    result.result.kind === 'lol.team.compositions' ||
    result.result.kind === 'lol.opponent.performance' ||
    result.result.kind === 'lol.side.performance' ||
    result.result.kind === 'val.agent.composition' ||
    result.result.kind === 'val.round.side-performance'
  )
}

function scoutingRows(result: QueryResult): { key: string; label: string; value: number }[] {
  const current = result.result as ScoutingChartResult
  if (current.kind === 'lol.player.champion-pool') {
    return current.rows.map((row) => ({
      key: `${row.team_id}:${row.player_id}:${row.champion_id}`,
      label: `${row.player_name} · ${row.champion_name}`,
      value: row.observed_game_count,
    }))
  }
  if (current.kind === 'lol.team.compositions') {
    return current.rows.map((row) => ({
      key: row.composition_id,
      label: `${row.team_name} · ${row.champion_names.join(' / ')}`,
      value: row.observed_game_count,
    }))
  }
  if (current.kind === 'lol.opponent.performance') {
    return current.rows.map((row) => ({
      key: row.opponent_id,
      label: row.opponent_name,
      value: row.game_count,
    }))
  }
  if (current.kind === 'val.agent.composition') {
    return current.rows.map((row) => ({
      key: `${row.team_id}:${row.agent_id}`,
      label: `${row.agent_name} · ${row.team_name}`,
      value: row.game_count,
    }))
  }
  if (current.kind === 'val.round.side-performance') {
    return current.rows.map((row) => ({
      key: `${row.team_id}:${row.side}`,
      label: `${row.team_name} · ${row.side === 'unknown' ? 'Unresolved' : row.side === 'attack' ? 'Attack' : 'Defense'}`,
      value: row.rounds_played,
    }))
  }
  return current.rows.map((row) => ({
    key: `${row.team_id}:${row.side}`,
    label: `${row.team_name} · ${row.side === 'unknown' ? 'Unresolved' : row.side === 'blue' ? 'Blue' : 'Red'}`,
    value: row.game_count,
  }))
}

function scoutingMaximum(result: QueryResult): number {
  return Math.max(1, ...scoutingRows(result).map((row) => row.value))
}

const titleId = computed(() => `chart-title-${props.instance.instance_id}`)
</script>

<template>
  <QueryStateView
    :instance-id="instance.instance_id"
    :state="state"
    @inspect-evidence="emit('inspect-evidence', $event)"
    @save-finding="emit('save-finding', $event)"
  >
    <template #default="{ result }">
      <figure
        v-if="result.result.kind === 'lol.draft.observed-counts'"
        class="flex flex-col gap-2"
        :aria-labelledby="titleId"
        data-testid="distribution-chart"
        data-result-kind="lol.draft.observed-counts"
      >
        <figcaption :id="titleId" class="text-xs text-text-secondary">
          Observed
          {{ draftResult(result).series.map((series) => seriesLabels[series]?.toLowerCase()).join(' and ') }}
          per champion in eligible {{ dataModeLabel(result) }} games.
        </figcaption>
        <ul class="flex gap-3 text-xs text-text-secondary" aria-hidden="true">
          <li v-for="series in draftResult(result).series" :key="series" class="flex items-center gap-1">
            <span class="inline-block size-2.5 rounded-sm" :class="seriesClass[series]" />
            {{ seriesLabels[series] }}
          </li>
        </ul>
        <ol class="flex flex-col gap-1.5">
          <li
            v-for="row in draftResult(result).rows"
            :key="row.champion_id"
            class="grid grid-cols-[minmax(8rem,12rem)_1fr] items-center gap-2 text-xs"
            :data-champion-id="row.champion_id"
          >
            <span class="min-w-0 break-words" :title="row.champion_name">{{ row.champion_name }}</span>
            <span class="flex flex-col gap-0.5">
              <span v-for="series in draftResult(result).series" :key="series" class="flex items-center gap-2">
                <span
                  class="h-2.5 rounded-sm"
                  :class="seriesClass[series]"
                  :style="{ width: `${(draftValue(row, series) / maximum(result)) * 100}%` }"
                  aria-hidden="true"
                />
                <span class="shrink-0 font-mono" :data-series="series">
                  {{ seriesLabels[series] }} {{ draftValue(row, series) }}
                </span>
              </span>
            </span>
          </li>
        </ol>
      </figure>
      <figure
        v-else-if="result.result.kind === 'lol.metadata.observed-champion-usage'"
        class="flex flex-col gap-2"
        :aria-labelledby="titleId"
        data-testid="distribution-chart"
        data-result-kind="lol.metadata.observed-champion-usage"
      >
        <figcaption :id="titleId" class="text-xs text-text-secondary">
          Observed champion usage per team in eligible {{ dataModeLabel(result) }} games.
        </figcaption>
        <ul class="flex gap-3 text-xs text-text-secondary" aria-hidden="true">
          <li class="flex items-center gap-1">
            <span class="inline-block size-2.5 rounded-sm bg-brand" />
            Observed games
          </li>
        </ul>
        <ol class="flex flex-col gap-1.5">
          <li
            v-for="row in usageResult(result).rows"
            :key="usageRowKey(row)"
            class="grid grid-cols-[minmax(9rem,14rem)_1fr] items-center gap-2 text-xs"
            :data-team-id="row.team_id"
            :data-champion-id="row.champion_id"
          >
            <span class="min-w-0 break-words" :title="`${row.team_name} · ${row.champion_name}`">
              {{ row.team_name }} · {{ row.champion_name }}
            </span>
            <span class="flex items-center gap-2">
              <span
                class="h-2.5 rounded-sm bg-brand"
                :style="{ width: `${(row.observed_game_count / maximum(result)) * 100}%` }"
                aria-hidden="true"
              />
              <span class="shrink-0 font-mono" data-series="observed_game">Observed games {{ row.observed_game_count }}</span>
            </span>
          </li>
        </ol>
      </figure>
      <figure
        v-else-if="isScoutingChart(result)"
        class="flex flex-col gap-2"
        :aria-labelledby="titleId"
        data-testid="distribution-chart"
        :data-result-kind="result.result.kind"
      >
        <figcaption :id="titleId" class="text-xs text-text-secondary">
          Observed {{ result.result.kind === 'lol.team.compositions' ? 'composition frequency' : 'game counts' }}
          in eligible {{ dataModeLabel(result) }} games.
        </figcaption>
        <ol class="flex flex-col gap-1.5">
          <li
            v-for="row in scoutingRows(result)"
            :key="row.key"
            class="grid grid-cols-[minmax(9rem,15rem)_1fr] items-center gap-2 text-xs"
          >
            <span class="min-w-0 break-words" :title="row.label">{{ row.label }}</span>
            <span class="flex items-center gap-2">
              <span
                class="h-2.5 rounded-sm bg-brand"
                :style="{ width: `${(row.value / scoutingMaximum(result)) * 100}%` }"
                aria-hidden="true"
              />
              <span class="shrink-0 font-mono" data-series="observed_game">Games {{ row.value }}</span>
            </span>
          </li>
        </ol>
      </figure>
    </template>
  </QueryStateView>
</template>
