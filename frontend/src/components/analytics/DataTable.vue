<script setup lang="ts">
import { computed } from 'vue'

import type { ChampionCount, QueryResult, TeamChampionUsageRow } from '@/api/client'
import type { FindingCapture } from '@/findings/findingCapture'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import type { ComponentInstance } from '@/renderer/registry'

import AgentIdentity from '@/components/AgentIdentity.vue'
import ChampionIdentity from '@/components/ChampionIdentity.vue'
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
type ValMapResult = Extract<QueryResult['result'], { kind: 'val.map.outcome-counts' }>
type ValAgentResult = Extract<QueryResult['result'], { kind: 'val.agent.composition' }>
type ValSideResult = Extract<QueryResult['result'], { kind: 'val.round.side-performance' }>
type ValOpponentResult = Extract<QueryResult['result'], { kind: 'val.opponent.performance' }>
type ValRoundResult = Extract<QueryResult['result'], { kind: 'val.round.outcomes' }>
type ValFirstEliminationResult = Extract<QueryResult['result'], { kind: 'val.first-elimination' }>
type ValEconomyResult = Extract<QueryResult['result'], { kind: 'val.economy' }>
type ValCastResult = Extract<QueryResult['result'], { kind: 'val.ability-casts' }>
type ValOperatorResult = Extract<QueryResult['result'], { kind: 'val.operator-events' }>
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

function valMapResult(result: QueryResult): ValMapResult {
  return result.result as ValMapResult
}

function valAgentResult(result: QueryResult): ValAgentResult {
  return result.result as ValAgentResult
}

function valSideResult(result: QueryResult): ValSideResult {
  return result.result as ValSideResult
}

function valOpponentResult(result: QueryResult): ValOpponentResult {
  return result.result as ValOpponentResult
}

function valRoundResult(result: QueryResult): ValRoundResult {
  return result.result as ValRoundResult
}

function valFirstEliminationResult(result: QueryResult): ValFirstEliminationResult {
  return result.result as ValFirstEliminationResult
}

function valEconomyResult(result: QueryResult): ValEconomyResult {
  return result.result as ValEconomyResult
}

function valCastResult(result: QueryResult): ValCastResult {
  return result.result as ValCastResult
}

function valOperatorResult(result: QueryResult): ValOperatorResult {
  return result.result as ValOperatorResult
}

function percent(value: number | null): string {
  return value === null ? '—' : `${(value * 100).toFixed(1)}%`
}

function sideLabel(side: 'blue' | 'red' | 'attack' | 'defense' | 'unknown'): string {
  if (side === 'unknown') return 'Unresolved'
  if (side === 'blue' || side === 'attack') return side === 'blue' ? 'Blue' : 'Attack'
  return side === 'red' ? 'Red' : 'Defense'
}

function overlapStatus(row: OverlapResult['rows'][number]): string {
  if (row.shared) return 'Shared'
  if (row.in_primary) return 'Primary only'
  return 'Comparison only'
}

function dataModeLabel(result: QueryResult): string {
  return result.synthetic ? 'demonstration data' : `data mode: ${result.data_mode}`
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
                <td class="py-1.5 pr-2">
                  <ChampionIdentity :champion-id="row.champion_id" :name="row.champion_name" />
                </td>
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
                <td class="py-1.5 pr-2">
                  <span class="flex flex-wrap gap-1">
                    <ChampionIdentity
                      v-for="(name, index) in row.champion_names"
                      :key="row.champion_ids[index]"
                      :champion-id="row.champion_ids[index] ?? ''"
                      :name="name"
                    />
                  </span>
                </td>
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
                <td class="py-1.5 pr-2">
                  <span class="flex flex-wrap gap-1">
                    <ChampionIdentity :champion-id="pair.champion_a_id" :name="pair.champion_a_name" />
                    <ChampionIdentity :champion-id="pair.champion_b_id" :name="pair.champion_b_name" />
                  </span>
                </td>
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
                <td class="py-1.5 pr-2">
                  <ChampionIdentity :champion-id="row.champion_id" :name="row.champion_name" />
                </td>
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
                <th scope="row" class="py-1.5 pr-2 font-normal">
                  <ChampionIdentity :champion-id="row.champion_id" :name="row.champion_name" />
                </th>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.primary_observed_game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.comparison_observed_game_count }}</td>
                <td class="py-1.5">{{ overlapStatus(row) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-if="queryResult!.result.kind === 'val.map.outcome-counts'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Map performance by recorded starting side ({{ dataModeLabel(queryResult!) }}); win rate = wins ÷ games.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Map</th>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valMapResult(queryResult!).rows"
                :key="`${row.map_id}:${row.team_id}:${row.side}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.map_name }}</th>
                <td class="py-1.5 pr-2">{{ row.team_name }}</td>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.wins }}–{{ row.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.agent.composition'"
          class="space-y-4"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Observed agent usage ({{ dataModeLabel(queryResult!) }}); frequency = agent maps ÷ team maps.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Agent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Maps</th>
                <th scope="col" class="py-1 text-right font-medium">Frequency</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valAgentResult(queryResult!).rows"
                :key="`${row.team_id}:${row.agent_id}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">
                  <AgentIdentity :agent-id="row.agent_id" :name="row.agent_name" />
                </th>
                <td class="py-1.5 pr-2">{{ row.team_name }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.game_count }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.usage_frequency) }}</td>
              </tr>
            </tbody>
          </table>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Five-agent compositions and historical outcomes; association is not causal synergy.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Map</th>
                <th scope="col" class="py-1 pr-2 font-medium">Composition</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valAgentResult(queryResult!).compositions"
                :key="row.composition_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2">{{ row.map_name }}</td>
                <td class="py-1.5 pr-2">
                  <span class="flex flex-wrap gap-1">
                    <AgentIdentity
                      v-for="(name, index) in row.agent_names"
                      :key="row.agent_ids[index]"
                      :agent-id="row.agent_ids[index] ?? ''"
                      :name="name"
                    />
                  </span>
                </td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.wins }}–{{ row.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.round.side-performance'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Round performance by recorded side ({{ dataModeLabel(queryResult!) }}); win rate = round wins ÷ rounds.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Rounds</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Wins</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Losses</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valSideResult(queryResult!).rows"
                :key="`${row.team_id}:${row.side}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.rounds_played }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.round_wins }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.round_losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.round_win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.opponent.performance'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Opponent performance by map ({{ dataModeLabel(queryResult!) }}).
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Opponent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Map</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Games</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valOpponentResult(queryResult!).rows"
                :key="`${row.opponent_id}:${row.map_id}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.opponent_name }}</th>
                <td class="py-1.5 pr-2">{{ row.map_name }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.game_count }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.wins }}–{{ row.losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.round.outcomes'"
          class="space-y-4"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Synthetic round outcomes and economy ({{ dataModeLabel(queryResult!) }}). Credits are fixture inputs, not purchases.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Date</th>
                <th scope="col" class="py-1 pr-2 font-medium">Map</th>
                <th scope="col" class="py-1 pr-2 font-medium">Round</th>
                <th scope="col" class="py-1 pr-2 font-medium">Phase</th>
                <th scope="col" class="py-1 pr-2 font-medium">Winner</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 text-right font-medium">Economy</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valRoundResult(queryResult!).rows.slice(0, 100)"
                :key="row.round_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.played_on }}</th>
                <td class="py-1.5 pr-2">{{ row.map_name }}</td>
                <td class="py-1.5 pr-2 font-mono">{{ row.round_number }}</td>
                <td class="py-1.5 pr-2">{{ row.round_phase }}</td>
                <td class="py-1.5 pr-2">{{ row.winning_team_name }}</td>
                <td class="py-1.5 pr-2">{{ row.side ? sideLabel(row.side) : 'All' }}</td>
                <td class="py-1.5 text-right font-mono">{{ JSON.stringify(row.economy_credits) }}</td>
              </tr>
            </tbody>
          </table>
          <p v-if="valRoundResult(queryResult!).rows.length > 100" class="text-xs text-text-secondary">
            Showing the first 100 rounds in this view; the evidence sample retains the full scope.
          </p>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Chronological cumulative round trend for the selected team</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Date</th>
                <th scope="col" class="py-1 pr-2 font-medium">Map</th>
                <th scope="col" class="py-1 pr-2 font-medium">Round</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Cumulative W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valRoundResult(queryResult!).trend_rows"
                :key="row.round_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.played_on }}</th>
                <td class="py-1.5 pr-2">{{ row.map_name }}</td>
                <td class="py-1.5 pr-2 font-mono">{{ row.round_number }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.cumulative_wins }}–{{ row.cumulative_losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.cumulative_win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.first-elimination'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <p class="text-xs text-text-secondary">
            {{ valFirstEliminationResult(queryResult!).rounds_with_first_elimination }} rounds had a recorded
            first elimination; {{ valFirstEliminationResult(queryResult!).rounds_without_elimination }} had no
            elimination record and are excluded from the share denominator.
          </p>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              First recorded eliminations by player, agent, and side ({{ dataModeLabel(queryResult!) }}).
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Player</th>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Agent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">First elims</th>
                <th scope="col" class="py-1 text-right font-medium">Share</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valFirstEliminationResult(queryResult!).rows"
                :key="`${row.team_id}:${row.player_id}:${row.agent_id}:${row.side}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.player_name }}</th>
                <td class="py-1.5 pr-2">{{ row.team_name }}</td>
                <td class="py-1.5 pr-2">
                  <AgentIdentity :agent-id="row.agent_id" :name="row.agent_name" />
                </td>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.first_elimination_count }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.share_of_rounds_with_first_elimination) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.economy'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Synthetic economy context ({{ dataModeLabel(queryResult!) }}); credit values are fixture inputs, not purchases.
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Team</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 font-medium">Phase</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Rounds</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">Average credits</th>
                <th scope="col" class="py-1 pr-2 text-right font-medium">W–L</th>
                <th scope="col" class="py-1 text-right font-medium">Win rate</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valEconomyResult(queryResult!).rows"
                :key="`${row.team_id}:${row.side}:${row.round_phase}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.team_name }}</th>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2">{{ row.round_phase }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.rounds_played }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ Math.round(row.average_credits) }}</td>
                <td class="py-1.5 pr-2 text-right font-mono">{{ row.round_wins }}–{{ row.round_losses }}</td>
                <td class="py-1.5 text-right font-mono">{{ percent(row.round_win_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.ability-casts'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <p class="text-xs text-text-secondary">
            Recorded cast locations at ability use only — not landing points, projectile endpoints, or effect areas.
            {{ valCastResult(queryResult!).sample.excluded_event_count }} low-quality or out-of-grid snapshots are excluded.
          </p>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Ability-cast event records ({{ dataModeLabel(queryResult!) }})</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Player</th>
                <th scope="col" class="py-1 pr-2 font-medium">Agent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Ability</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 font-medium">Round</th>
                <th scope="col" class="py-1 pr-2 font-medium">Location</th>
                <th scope="col" class="py-1 font-medium">Source</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valCastResult(queryResult!).rows.slice(0, 100)"
                :key="row.event_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.player_name }}</th>
                <td class="py-1.5 pr-2">{{ row.agent_name }}</td>
                <td class="py-1.5 pr-2">{{ row.ability_name }}</td>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2 font-mono">{{ row.round_number }}</td>
                <td class="py-1.5 pr-2 font-mono">{{ row.x }}, {{ row.y }}</td>
                <td class="py-1.5 break-all font-mono text-xs">{{ row.source_ref }}</td>
              </tr>
            </tbody>
          </table>
          <p v-if="valCastResult(queryResult!).rows.length > 100" class="text-xs text-text-secondary">
            Showing the first 100 cast records; the evidence sample retains the full scope.
          </p>
        </div>

        <div
          v-else-if="queryResult!.result.kind === 'val.operator-events'"
          class="space-y-3"
          data-testid="data-table"
          :data-result-kind="queryResult!.result.kind"
        >
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">
              Operator-event distribution by map, side, player, agent, and round phase
              ({{ dataModeLabel(queryResult!) }}).
            </caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Map</th>
                <th scope="col" class="py-1 pr-2 font-medium">Player</th>
                <th scope="col" class="py-1 pr-2 font-medium">Agent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 font-medium">Phase</th>
                <th scope="col" class="py-1 pr-2 font-medium">Event</th>
                <th scope="col" class="py-1 text-right font-medium">Count</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valOperatorResult(queryResult!).distribution"
                :key="`${row.map_id}:${row.team_id}:${row.player_id}:${row.agent_id}:${row.side}:${row.round_phase}:${row.event_type}`"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.map_name }}</th>
                <td class="py-1.5 pr-2">{{ row.player_name }}</td>
                <td class="py-1.5 pr-2">
                  <AgentIdentity :agent-id="row.agent_id" :name="row.agent_name" />
                </td>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2">{{ row.round_phase }}</td>
                <td class="py-1.5 pr-2">{{ row.event_type }}</td>
                <td class="py-1.5 text-right font-mono">{{ row.event_count }}</td>
              </tr>
            </tbody>
          </table>
          <p class="text-xs text-text-secondary">
            Explicit synthetic operator-related events only. No weapon purchases, continuous movement, exact
            sightlines, or future effectiveness are inferred.
            {{ valOperatorResult(queryResult!).sample.excluded_event_count }} events lack coordinates and are
            excluded from map markers but retained here.
          </p>
          <table class="w-full text-left text-sm">
            <caption class="pb-2 text-left text-text-secondary">Operator-related event records ({{ dataModeLabel(queryResult!) }})</caption>
            <thead class="border-b text-text-secondary">
              <tr>
                <th scope="col" class="py-1 pr-2 font-medium">Player</th>
                <th scope="col" class="py-1 pr-2 font-medium">Agent</th>
                <th scope="col" class="py-1 pr-2 font-medium">Event</th>
                <th scope="col" class="py-1 pr-2 font-medium">Side</th>
                <th scope="col" class="py-1 pr-2 font-medium">Phase</th>
                <th scope="col" class="py-1 pr-2 font-medium">Location</th>
                <th scope="col" class="py-1 font-medium">Source</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in valOperatorResult(queryResult!).rows.slice(0, 100)"
                :key="row.event_id"
                class="border-b border-border/50"
              >
                <th scope="row" class="py-1.5 pr-2 font-normal">{{ row.player_name }}</th>
                <td class="py-1.5 pr-2">{{ row.agent_name }}</td>
                <td class="py-1.5 pr-2">{{ row.event_type }}</td>
                <td class="py-1.5 pr-2">{{ sideLabel(row.side) }}</td>
                <td class="py-1.5 pr-2">{{ row.round_phase }}</td>
                <td class="py-1.5 pr-2 font-mono">
                  {{ row.x === null ? 'no coordinates' : `${row.x}, ${row.y}` }}
                </td>
                <td class="py-1.5 break-all font-mono text-xs">{{ row.source_ref }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </template>
  </QueryStateView>
</template>
