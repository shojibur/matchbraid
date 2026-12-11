<script setup lang="ts">
import { X } from '@lucide/vue'
import { nextTick, ref, shallowRef, watch } from 'vue'

import { ApiError, type EvidenceRecord } from '@/api/client'
import { useApi } from '@/api/inject'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import StatusIndicator from '@/components/StatusIndicator.vue'
import { Button } from '@/components/ui/button'

/**
 * The single Evidence DNA drawer. It resolves the opaque reference returned by the executed query,
 * so what it shows always describes that exact execution, not the current filter selection.
 */
const props = defineProps<{ evidenceRef: string | null }>()
const emit = defineEmits<{ close: [] }>()
const api = useApi()

const status = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
const record = shallowRef<EvidenceRecord | null>(null)
const error = shallowRef<ApiError | null>(null)
const closeButton = ref<InstanceType<typeof Button> | null>(null)
let ticket = 0

const classificationLabels: Record<string, string> = {
  directly_observed_event: 'Directly observed event',
  verified_derived_calculation: 'Verified derived calculation',
  historical_association: 'Historical association',
  deterministic_rule_validation: 'Deterministic rule validation',
  coach_authored_observation: 'Coach-authored observation',
  ai_generated_interpretation: 'AI-generated interpretation',
  hypothetical_scenario: 'Hypothetical scenario',
  insufficient_evidence: 'Insufficient evidence',
}

async function load(reference: string): Promise<void> {
  const current = ++ticket
  status.value = 'loading'
  record.value = null
  error.value = null
  try {
    const loaded = await api.evidence(reference)
    if (current === ticket) {
      record.value = loaded
      status.value = 'ready'
    }
  } catch (caught) {
    if (current === ticket) {
      error.value =
        caught instanceof ApiError
          ? caught
          : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
      status.value = 'error'
    }
  }
}

watch(
  () => props.evidenceRef,
  async (reference) => {
    if (reference === null) {
      ticket += 1
      status.value = 'idle'
      record.value = null
      return
    }
    void load(reference)
    await nextTick()
    ;(closeButton.value?.$el as HTMLElement | undefined)?.focus()
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="evidenceRef" class="fixed inset-0 z-40 flex justify-end bg-black/50" @click.self="emit('close')">
    <aside
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-title"
      class="flex h-full w-full max-w-xl flex-col gap-4 overflow-y-auto border-l bg-sidebar p-5 text-sm"
      data-testid="evidence-drawer"
      @keydown.escape="emit('close')"
    >
      <header class="flex items-start justify-between gap-3">
        <div>
          <h2 id="evidence-title" class="text-base font-semibold">Evidence DNA</h2>
          <p class="font-mono text-xs text-text-secondary">{{ evidenceRef }}</p>
        </div>
        <Button ref="closeButton" variant="ghost" size="sm" aria-label="Close evidence" data-testid="close-evidence" @click="emit('close')">
          <X class="size-4" aria-hidden="true" />
        </Button>
      </header>

      <LoadingState v-if="status === 'loading'" label="Loading evidence" />
      <ErrorState v-else-if="status === 'error'" title="Evidence could not be loaded" :error="error" />
      <template v-else-if="status === 'ready' && record">
        <div class="flex flex-wrap gap-2">
          <StatusIndicator
            :tone="record.classification === 'insufficient_evidence' ? 'warning' : 'info'"
            :label="classificationLabels[record.classification] ?? record.classification"
            data-testid="evidence-classification"
          />
          <StatusIndicator v-if="record.synthetic" tone="warning" label="Synthetic data" />
        </div>

        <section aria-labelledby="ev-metric" class="flex flex-col gap-1">
          <h3 id="ev-metric" class="font-medium">Metric</h3>
          <p>{{ record.metric_name }}</p>
          <p class="font-mono text-xs text-text-secondary">
            {{ record.metric_id }} · v{{ record.metric_version }} · calculation {{ record.calculation_version }}
          </p>
          <p class="text-text-secondary">{{ record.calculation_definition }}</p>
          <p class="text-text-secondary"><span class="text-text">Unit of analysis:</span> {{ record.unit_of_analysis }}</p>
        </section>

        <section aria-labelledby="ev-filters" class="flex flex-col gap-1">
          <h3 id="ev-filters" class="font-medium">Applied filters</h3>
          <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1" data-testid="evidence-filters">
            <template v-for="item in record.applied_filters" :key="item.filter_id">
              <dt class="text-text-secondary">{{ item.label }}</dt>
              <dd :data-filter-id="item.filter_id">{{ item.value_label ?? 'All' }}</dd>
            </template>
          </dl>
        </section>

        <section aria-labelledby="ev-sample" class="flex flex-col gap-1">
          <h3 id="ev-sample" class="font-medium">Sample</h3>
          <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1" data-testid="evidence-sample">
            <dt class="text-text-secondary">Eligible games</dt>
            <dd data-field="eligible">{{ record.sample.eligible_game_count }}</dd>
            <dt class="text-text-secondary">Excluded games</dt>
            <dd data-field="excluded">{{ record.sample.excluded_game_count }}</dd>
            <dt class="text-text-secondary">Coverage</dt>
            <dd>{{ record.sample.coverage_numerator }} of {{ record.sample.coverage_denominator }} games in scope</dd>
            <dt class="text-text-secondary">Counted actions</dt>
            <dd>{{ record.sample.counted_pick_actions }} picks · {{ record.sample.counted_ban_actions }} bans</dd>
            <dt class="text-text-secondary">Duplicates collapsed</dt>
            <dd>{{ record.sample.duplicate_records_ignored }}</dd>
            <dt class="text-text-secondary">Boundaries</dt>
            <dd>
              {{ record.sample.eligible_series_count }} series ·
              patches {{ record.sample.eligible_patches.join(', ') || 'none' }} ·
              {{ record.sample.first_played_on ?? '—' }} to {{ record.sample.last_played_on ?? '—' }}
            </dd>
          </dl>
          <ul v-if="record.sample.exclusion_reasons.length" class="list-disc pl-5 text-text-secondary" data-testid="evidence-exclusions">
            <li v-for="item in record.sample.exclusion_reasons" :key="item.code">
              <span class="font-mono text-xs">{{ item.code }}</span> ({{ item.game_count }}) — {{ item.description }}
            </li>
          </ul>
        </section>

        <section aria-labelledby="ev-dataset" class="flex flex-col gap-1">
          <h3 id="ev-dataset" class="font-medium">Dataset and execution</h3>
          <p class="font-mono text-xs text-text-secondary">
            {{ record.dataset_id }} · {{ record.dataset_version }} · {{ record.dataset_digest }}
          </p>
          <p class="font-mono text-xs text-text-secondary">
            workspace revision {{ record.workspace_revision }} · {{ record.instance_id }} ({{ record.component_id }}) ·
            registry {{ record.registry_version }}
          </p>
        </section>

        <section aria-labelledby="ev-policy" class="flex flex-col gap-1">
          <h3 id="ev-policy" class="font-medium">Eligibility policy</h3>
          <ul class="list-disc pl-5 text-text-secondary">
            <li v-for="rule in record.eligibility_policy" :key="rule">{{ rule }}</li>
          </ul>
        </section>

        <section aria-labelledby="ev-sources" class="flex flex-col gap-1">
          <h3 id="ev-sources" class="font-medium">Synthetic source references</h3>
          <ul class="flex flex-col gap-0.5 font-mono text-xs text-text-secondary" data-testid="evidence-sources">
            <li v-for="item in record.source_references" :key="item.ref">
              {{ item.ref }} — {{ item.status }}<template v-if="item.exclusion_reason"> ({{ item.exclusion_reason }})</template>
            </li>
          </ul>
          <p v-if="record.source_references_truncated" class="text-xs text-warning">Only the first references are listed.</p>
        </section>

        <section aria-labelledby="ev-limits" class="flex flex-col gap-1">
          <h3 id="ev-limits" class="font-medium">Known limitations</h3>
          <ul class="list-disc pl-5 text-text-secondary">
            <li v-for="item in record.limitations" :key="item">{{ item }}</li>
          </ul>
        </section>
      </template>
    </aside>
  </div>
</template>
