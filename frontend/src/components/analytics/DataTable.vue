<script setup lang="ts">
import { computed } from 'vue'

import type { ChampionCount, QueryResult, TeamChampionUsageRow } from '@/api/client'
import type { FindingCapture } from '@/findings/findingCapture'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { ComponentInstance } from '@/renderer/registry'

import QueryStateView from './QueryStateView.vue'

/** Tabular view of the same registered metric contract the chart consumes, for either result kind. */
const props = defineProps<{ instance: ComponentInstance; state?: QueryState; workspaceId?: string }>()
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'save-finding': [capture: FindingCapture]
}>()

type DraftResult = Extract<QueryResult['result'], { kind: 'lol.draft.observed-counts' }>
type UsageResult = Extract<QueryResult['result'], { kind: 'lol.metadata.observed-champion-usage' }>
type PlayerPoolResult = Extract<QueryResult['result'], { kind: 'lol.player.champion-pool' }>
type CompositionsResult = Extract<QueryResult['result'], { kind: 'lol.team.compositions' }>
type OpponentResult = Extract<QueryResult['result'], { kind: 'lol.opponent.performance' }>
type SideResult = Extract<QueryResult['result'], { kind: 'lol.side.performance' }>
type PatchResult = Extract<QueryResult['result'], { kind: 'lol.patch.intelligence' }>
type OverlapResult = Extract<QueryResult['result'], { kind: 'lol.champion-pool.overlap' }>
type Series = DraftResult['series'][number]

const queryResult = computed<QueryResult | null>(() =>
  props.state?.status === 'ready' ? props.state.result : null,
)

function draftResult(result: QueryResult): DraftResult {
  return result.result as DraftResult
}

function usageResult(result: QueryResult): UsageResult {
  return result.result as UsageResult
}

function playerResult(result: QueryResult): PlayerPoolResult {
  return result.result as PlayerPoolResult
}

function compositionsResult(result: QueryResult): CompositionsResult {
  return result.result as CompositionsResult
}

function opponentResult(result: QueryResult): OpponentResult {
  return result.result as OpponentResult
}

function sideResult(result: QueryResult): SideResult {
  return result.result as SideResult
}

function patchResult(result: QueryResult): PatchResult {
  return result.result as PatchResult
}

function overlapResult(result: QueryResult): OverlapResult {
  return result.result as OverlapResult
}

function percent(value: number | null): string {
  return value === null ? '—' : `${(value * 100).toFixed(1)}%`
}

function sideLabel(side: 'blue' | 'red' | 'unknown'): string {
  return side === 'unknown' ? 'Unresolved' : side === 'blue' ? 'Blue' : 'Red'
}

function overlapStatus(row: OverlapResult['rows'][number]): string {
  if (row.shared) return 'Shared'
  if (row.in_primary) return 'Primary only'
  return 'Comparison only'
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
        v-else-if="result.result.kind === 'lol.metadata.observed-champion-usage'"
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

      <template v-else>
        <div
          v-if="queryResult!.result.kind === 'lol.player.champion-pool'"
          class="space-y-4"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Observed player champion pools ({{ dataModeLabel(queryResult!) }})
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Player</th>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Champion</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 text-right font-medium">Frequency</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in playerResult(queryResult!).rows"
                :key="`${row.team_id}:${row.player_id}:${row.champion_id}`"
                class="border-b border-border/50"
                :data-player-id="row.player_id"
                :data-champion-id="row.champion_id"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.player_name }}</th>
                <td class="py-1.5 pr-2">{{ row.team_name }}</td>
                <td class="py-1.5 pr-2">{{ row.champion_name }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.observed_game_count }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.usage_frequency) }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Player pool diversity</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Player</th>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Eligible games</th>
                <th scope="col" class="py-1 text-right font-medium">Distinct champions</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="player in playerResult(queryResult!).players"
                :key="`${player.team_id}:${player.player_id}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ player.player_name }}</th>
                <td class="py-1.5 pr-2">{{ player.team_name }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ player.observed_game_count }}</td>
                <td class="py-1.5 text-right font-mono">{{ player.distinct_champion_count }}</td>
              </tr>
            </tbody>
          </table>
          <p v-if="playerResult(queryResult!).overlap_coefficient !== null" class="text-xs text-text-secondary">
            Shared champions: {{ playerResult(queryResult!).shared_champion_count }} · overlap coefficient
            {{ percent(playerResult(queryResult!).overlap_coefficient) }} (shared ÷ smaller observed pool)
          </p>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'lol.team.compositions'"
          class="space-y-4"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Five-champion compositions and historical outcomes ({{ dataModeLabel(queryResult!) }}). Association is not causal synergy.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Composition</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in compositionsResult(queryResult!).rows"
                :key="row.composition_id"
                class="border-b border-border/50"
                :data-composition-id="row.composition_id"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2">{{ row.champion_names.join(' · ') }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.observed_game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.wins }}–{{ row.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Champion pair co-occurrence</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Pair</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="pair in compositionsResult(queryResult!).pairs"
                :key="`${pair.team_id}:${pair.champion_a_id}:${pair.champion_b_id}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ pair.team_name }}</th>
                <td class="py-1.5 pr-2">{{ pair.champion_a_name }} · {{ pair.champion_b_name }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ pair.observed_game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ pair.wins }}–{{ pair.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(pair.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'lol.opponent.performance'"
          class="space-y-4"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Historical performance by opponent ({{ dataModeLabel(queryResult!) }}); win rate = wins ÷ games in the row.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Opponent</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Wins</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Losses</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in opponentResult(queryResult!).rows"
                :key="row.opponent_id"
                class="border-b border-border/50"
                :data-opponent-id="row.opponent_id"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.opponent_name }}</th>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.wins }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Performance by patch</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Opponent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Patch</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in opponentResult(queryResult!).patch_rows"
                :key="`${row.opponent_id}:${row.patch}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.opponent_name }}</th>
                <td class="py-1.5 pr-2">{{ row.patch }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.wins }}–{{ row.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Recent match history (newest first)</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Date</th>
                <th scope="col" class="py-1 pr-2 font-medium">Opponent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Patch</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 text-right font-medium">Result</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="game in opponentResult(queryResult!).recent_games"
                :key="game.game_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ game.played_on }}</th>
                <td class="py-1.5 pr-2">{{ game.opponent_name }}</td>
                <td class="py-1.5 pr-2">{{ game.patch }}</td>
                <td class="py-1.5 pr-2">{{ sideLabel(game.side) }}</td>
                <td class="py-1.5 text-right font-mono">{{ game.result === 'win' ? 'Win' : 'Loss' }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Chronological cumulative trend</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Date</th>
                <th scope="col" class="py-1 pr-2 font-medium">Opponent</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Cumulative W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Cumulative win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in opponentResult(queryResult!).trend_rows"
                :key="row.game_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.played_on }}</th>
                <td class="py-1.5 pr-2">{{ row.opponent_name }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.cumulative_wins }}–{{ row.cumulative_losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.cumulative_win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'lol.side.performance'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <p class="text-xs text-text-secondary">
            {{ sideResult(queryResult!).unassigned_game_count }} games have unresolved side assignments; they are
            reported as “Unresolved” and never assigned to blue or red.
          </p>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Side performance ({{ dataModeLabel(queryResult!) }}); win rate = wins ÷ side games.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Wins</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Losses</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in sideResult(queryResult!).rows"
                :key="`${row.team_id}:${row.side}`"
                class="border-b border-border/50"
                :data-side="row.side"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.wins }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'lol.patch.intelligence'"
          class="space-y-4"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <p class="text-xs text-text-secondary">
            Comparing {{ patchResult(queryResult!).current_patch ?? 'no current patch' }} with
            {{ patchResult(queryResult!).comparison_patch ?? 'no comparison patch' }}. Changes describe observed
            history, not balance causation.
          </p>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Champion usage changes</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Champion</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Current</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Comparison</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Delta</th>
                <th scope="col" class="py-1 text-right font-medium">Change</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in patchResult(queryResult!).rows"
                :key="`${row.team_id}:${row.champion_id}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2">{{ row.champion_name }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.current_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.comparison_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.delta }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.usage_change) }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Team champion-pool changes</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Distinct now</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Distinct then</th>
                <th scope="col" class="py-1 pr-2 font-medium">Added</th>
                <th scope="col" class="py-1 font-medium">Removed</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in patchResult(queryResult!).team_pool_changes"
                :key="row.team_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.current_distinct_champions }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.comparison_distinct_champions }}</td>
                <td class="py-1.5 pr-2">{{ row.added_champion_names.join(', ') || '—' }}</td>
                <td class="py-1.5">{{ row.removed_champion_names.join(', ') || '—' }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Composition frequency changes</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Composition</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Current</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Comparison</th>
                <th scope="col" class="py-1 text-right font-medium">Delta</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in patchResult(queryResult!).composition_changes"
                :key="`${row.team_id}:${row.champion_ids.join('-')}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2">{{ row.champion_names.join(' · ') }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.current_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.comparison_count }}</td>
                <td class="py-1.5 text-right font-mono">{{ row.delta }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Historical performance comparisons</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Current W–L</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Current win rate</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Comparison W–L</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Comparison win rate</th>
                <th scope="col" class="py-1 text-right font-medium">Win-rate delta</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in patchResult(queryResult!).performance_changes"
                :key="row.team_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.current_wins }}–{{ row.current_losses }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ percent(row.current_win_rate) }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.comparison_wins }}–{{ row.comparison_losses }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ percent(row.comparison_win_rate) }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate_delta) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'lol.champion-pool.overlap'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <p class="text-xs text-text-secondary">
            {{ overlapResult(queryResult!).primary_label }} vs {{ overlapResult(queryResult!).comparison_label }} ·
            shared {{ overlapResult(queryResult!).shared_champion_count }} · primary-only
            {{ overlapResult(queryResult!).primary_exclusive_count }} · comparison-only
            {{ overlapResult(queryResult!).comparison_exclusive_count }} · overlap coefficient
            {{ percent(overlapResult(queryResult!).overlap_coefficient) }} (shared ÷ smaller observed pool).
            Observed historical usage only; coach-authored preferences are not read.
          </p>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Champion pool overlap ({{ dataModeLabel(queryResult!) }})
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Champion</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Primary games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Comparison games</th>
                <th scope="col" class="py-1 font-medium">Observed status</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in overlapResult(queryResult!).rows"
                :key="row.champion_id"
                class="border-b border-border/50"
                :data-champion-id="row.champion_id"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.champion_name }}</th>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.primary_observed_game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.comparison_observed_game_count }}</td>
                <td class="py-1.5">{{ overlapStatus(row) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </template>
  </QueryStateView>
</template>
