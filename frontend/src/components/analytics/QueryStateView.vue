<script setup lang="ts">
import { computed } from 'vue'

import type { QueryResult } from '@/api/client'
import { captureFromQueryResult, type FindingCapture } from '@/findings/findingCapture'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import { Button } from '@/components/ui/button'

/**
 * Shared analytical states for every metric-backed renderer: loading, error, no eligible games,
 * no matching observations, and the ready content slot with its sample summary and evidence entry.
 * The result union (draft counts vs metadata usage) controls the sample wording.
 */
const props = defineProps<{ instanceId: string; state?: QueryState }>()
const emit = defineEmits<{
  'inspect-evidence': [reference: string]
  'save-finding': [capture: FindingCapture]
}>()
defineSlots<{ default(props: { result: QueryResult }): unknown }>()

type UsageResult = Extract<QueryResult['result'], { kind: 'lol.metadata.observed-champion-usage' }>
type DraftResult = Extract<QueryResult['result'], { kind: 'lol.draft.observed-counts' }>
type SideResult = Extract<QueryResult['result'], { kind: 'lol.side.performance' }>

const result = computed<QueryResult | null>(() => (props.state?.status === 'ready' ? props.state.result : null))
const sample = computed(() => result.value?.result.sample ?? null)
const modeLabel = computed(() => {
  const current = result.value
  if (!current) return ''
  return current.synthetic ? 'Demonstration data' : `Data mode: ${current.data_mode}`
})

function usageSample(value: QueryResult): UsageResult['sample'] {
  return (value.result as UsageResult).sample
}

function draftSample(value: QueryResult): DraftResult['sample'] {
  return (value.result as DraftResult).sample
}

function dataMode(value: QueryResult): string {
  return value.synthetic ? 'demonstration' : value.data_mode
}

function noMatchDescription(value: QueryResult): string {
  if (value.result.kind === 'lol.metadata.observed-champion-usage') {
    return 'Eligible games exist, but none contain a roster observation for the selected filters.'
  }
  if (value.result.kind === 'lol.draft.observed-counts') {
    return 'Eligible games exist, but none contain an action of the selected type.'
  }
  if (value.result.kind === 'val.ability-casts') {
    return 'No validated in-grid cast snapshots match the selected map and context filters.'
  }
  if (value.result.kind === 'val.operator-events') {
    return 'No explicitly classified operator-related events match the selected filters.'
  }
  return 'Eligible games exist, but no observations match the selected filters.'
}

function sideResult(value: QueryResult): SideResult {
  return value.result as SideResult
}

const valorantSample = computed(() => {
  const current = result.value?.result.sample
  return current && 'counted_events' in current ? current : null
})

function saveFinding(): void {
  const current = result.value
  if (current) emit('save-finding', captureFromQueryResult(current, props.instanceId))
}
</script>

<template>
  <div class="flex h-full flex-col gap-3" :data-query-state="state?.status ?? 'loading'">
    <LoadingState v-if="!state || state.status === 'loading'" label="Running query" />
    <ErrorState v-else-if="state.status === 'error'" title="The query failed" :error="state.error" />
    <template v-else-if="result && sample">
      <EmptyState
        v-if="result.status === 'no_eligible_games'"
        title="No eligible games"
        :description="
          sample.in_scope_game_count === 0
            ? `No ${dataMode(result)} games match the selected filters.`
            : `All ${sample.in_scope_game_count} games in scope were excluded. The evidence lists the reasons.`
        "
        data-testid="no-eligible-games"
      />
      <EmptyState
        v-else-if="result.result.rows.length === 0"
        title="No matching observations"
        :description="noMatchDescription(result)"
        data-testid="no-observations"
      />
      <div v-else class="min-w-0 flex-1 overflow-x-auto">
        <slot :result="result" />
      </div>

      <footer class="mt-auto flex flex-wrap items-center justify-between gap-2 border-t pt-2 text-xs text-text-secondary">
        <p data-testid="sample-summary">
          <span class="font-medium text-warning">{{ modeLabel }}</span> ·
          {{ sample.eligible_game_count }} eligible of {{ sample.in_scope_game_count }} games in scope
          ({{ sample.excluded_game_count }} excluded)
          <template v-if="result.result.kind === 'lol.metadata.observed-champion-usage'">
            · {{ usageSample(result).counted_roster_observations }} roster observations counted
          </template>
          <template v-else-if="result.result.kind === 'lol.draft.observed-counts'">
            · {{ draftSample(result).counted_pick_actions }} picks and
            {{ draftSample(result).counted_ban_actions }} bans counted
          </template>
          <template v-else-if="result.result.kind === 'lol.side.performance'">
            · {{ sideResult(result).unassigned_game_count }} games with unresolved side assignments
          </template>
          <template v-else-if="result.result.kind === 'val.ability-casts'">
            · {{ result.result.sample.counted_events }} cast snapshots counted
            <span v-if="result.result.sample.excluded_event_count > 0">
              · {{ result.result.sample.excluded_event_count }} snapshots excluded by quality
            </span>
          </template>
          <template v-else-if="result.result.kind === 'val.operator-events'">
            · {{ result.result.sample.counted_events }} operator events counted
          </template>
          <template v-else-if="valorantSample">
            · {{ valorantSample.counted_events }} events counted
          </template>
          <template v-else>
            · {{ result.result.rows.length }} result rows
          </template>
        </p>
        <div class="flex shrink-0 gap-2">
          <Button
            variant="outline"
            size="sm"
            :data-testid="`save-finding-${instanceId}`"
            @click="saveFinding"
          >
            Save finding
          </Button>
          <Button
            variant="outline"
            size="sm"
            :data-testid="`evidence-button-${instanceId}`"
            @click="emit('inspect-evidence', result.evidence_ref)"
          >
            Evidence
          </Button>
        </div>
      </footer>
    </template>
  </div>
</template>
