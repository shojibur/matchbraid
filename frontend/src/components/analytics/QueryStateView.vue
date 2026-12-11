<script setup lang="ts">
import { computed } from 'vue'

import type { QueryResult } from '@/api/client'
import type { QueryState } from '@/analytics/useWorkspaceQueries'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import { Button } from '@/components/ui/button'

/**
 * Shared analytical states for every metric-backed renderer: loading, error, no eligible games,
 * no matching observations, and the ready content slot with its sample summary and evidence entry.
 */
const props = defineProps<{ instanceId: string; state?: QueryState }>()
const emit = defineEmits<{ 'inspect-evidence': [reference: string] }>()
defineSlots<{ default(props: { result: QueryResult }): unknown }>()

const result = computed<QueryResult | null>(() => (props.state?.status === 'ready' ? props.state.result : null))
const sample = computed(() => result.value?.result.sample ?? null)
</script>

<template>
  <div class="flex h-full flex-col gap-3" :data-query-state="state?.status ?? 'loading'">
    <LoadingState v-if="!state || state.status === 'loading'" label="Running synthetic query" />
    <ErrorState v-else-if="state.status === 'error'" title="The query failed" :error="state.error" />
    <template v-else-if="result && sample">
      <EmptyState
        v-if="result.status === 'no_eligible_games'"
        title="No eligible games"
        :description="
          sample.in_scope_game_count === 0
            ? 'No synthetic games match the selected filters.'
            : `All ${sample.in_scope_game_count} games in scope were excluded. The evidence lists the reasons.`
        "
        data-testid="no-eligible-games"
      />
      <EmptyState
        v-else-if="result.result.rows.length === 0"
        title="No matching observations"
        description="Eligible games exist, but none contain an action of the selected type."
        data-testid="no-observations"
      />
      <slot v-else :result="result" />

      <footer class="mt-auto flex flex-wrap items-center justify-between gap-2 border-t pt-2 text-xs text-text-secondary">
        <p data-testid="sample-summary">
          <span class="font-medium text-warning">Synthetic</span> ·
          {{ sample.eligible_game_count }} eligible of {{ sample.in_scope_game_count }} games in scope
          ({{ sample.excluded_game_count }} excluded) · {{ sample.counted_pick_actions }} picks and
          {{ sample.counted_ban_actions }} bans counted
        </p>
        <Button
          variant="outline"
          size="sm"
          :data-testid="`evidence-button-${instanceId}`"
          @click="emit('inspect-evidence', result.evidence_ref)"
        >
          Evidence
        </Button>
      </footer>
    </template>
  </div>
</template>
