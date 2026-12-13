<script setup lang="ts">
import { X } from '@lucide/vue'
import { nextTick, computed, ref, shallowRef, watch } from 'vue'

import {
  ApiError,
  type EvidenceRecord,
  type SampleSummary,
  type UsageSampleSummary,
  type ValorantSampleSummary,
} from '@/api/client'
import { useApi } from '@/api/inject'
import ErrorState from '@/components/ErrorState.vue'
import { classificationFor } from '@/findings/classification'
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

const sample = computed(() => record.value?.sample ?? null)
const usageSample = computed<UsageSampleSummary | null>(() => {
  const value = record.value?.sample
  return value && 'counted_roster_observations' in value ? value : null
})
const draftSample = computed<SampleSummary | null>(() => {
  const value = record.value?.sample
  return value && 'counted_pick_actions' in value ? value : null
})
const valorantSample = computed<ValorantSampleSummary | null>(() => {
  const value = record.value?.sample
  return value && 'counted_events' in value ? value : null
})
const patchSample = computed(() => {
  const value = record.value?.sample
  return value && 'eligible_patches' in value ? value : null
})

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
            :tone="classificationFor(record.classification).tone"
            :label="classificationFor(record.classification).label"
            data-testid="evidence-classification"
          />
          <StatusIndicator v-if="record.synthetic" tone="warning" label="Synthetic data" />
          <StatusIndicator v-else tone="neutral" :label="`Data mode: ${record.data_mode}`" />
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

        <section
          v-if="record.rule_context"
          aria-labelledby="ev-rules"
          class="flex flex-col gap-1"
          data-testid="evidence-rule-context"
        >
          <h3 id="ev-rules" class="font-medium">Rule context</h3>
          <p>
            {{ record.rule_context.rules_profile_id }} · profile version {{ record.rule_context.rules_profile_version }}
          </p>
          <p>
            Source:
            <a
              :href="record.rule_context.rules_source_url"
              target="_blank"
              rel="noreferrer noopener"
              class="underline"
            >
              {{ record.rule_context.rules_source_title }}
            </a>
          </p>
          <p class="font-mono text-xs break-all text-text-secondary" data-testid="evidence-scenario-digest">
            Scenario digest: {{ record.rule_context.scenario_digest }}
          </p>
          <div>
            <h4 class="font-medium">Findings</h4>
            <p v-if="record.rule_context.findings.length === 0" class="text-text-secondary" data-testid="evidence-rule-findings-empty">
              No rule findings for this scenario.
            </p>
            <ul v-else class="flex flex-col gap-1" data-testid="evidence-rule-findings">
              <li v-for="finding in record.rule_context.findings" :key="`${finding.code}:${finding.game_id}:${finding.champion_id}`">
                <span class="font-mono text-xs">{{ finding.code }}</span> — {{ finding.message }}
                <span v-if="finding.projected" class="text-warning">(projected)</span>
              </li>
            </ul>
          </div>
        </section>

        <section
          v-if="record.comparison_context"
          aria-labelledby="ev-comparison"
          class="flex flex-col gap-1"
          data-testid="evidence-comparison-context"
        >
          <h3 id="ev-comparison" class="font-medium">Scenario comparison</h3>
          <p>
            {{ record.comparison_context.left_name }} vs
            {{ record.comparison_context.right_name }}
          </p>
          <p>{{ record.comparison_context.differing_games }} differing games</p>
          <p class="font-mono text-xs break-all text-text-secondary">
            Left: {{ record.comparison_context.left_digest }}
          </p>
          <p class="font-mono text-xs break-all text-text-secondary">
            Right: {{ record.comparison_context.right_digest }}
          </p>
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

        <section v-if="sample" aria-labelledby="ev-sample" class="flex flex-col gap-1">
          <h3 id="ev-sample" class="font-medium">Sample</h3>
          <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1" data-testid="evidence-sample">
            <dt class="text-text-secondary">Eligible games</dt>
            <dd data-field="eligible">{{ sample.eligible_game_count }}</dd>
            <dt class="text-text-secondary">Excluded games</dt>
            <dd data-field="excluded">{{ sample.excluded_game_count }}</dd>
            <dt class="text-text-secondary">Coverage</dt>
            <dd>{{ sample.coverage_numerator }} of {{ sample.coverage_denominator }} games in scope</dd>
            <template v-if="valorantSample">
              <dt class="text-text-secondary">Counted events</dt>
              <dd data-field="counted-events">{{ valorantSample.counted_events }}</dd>
              <dt class="text-text-secondary">Events excluded from spatial view</dt>
              <dd data-field="excluded-events">{{ valorantSample.excluded_event_count }}</dd>
            </template>
            <template v-else-if="usageSample">
              <dt class="text-text-secondary">Counted roster observations</dt>
              <dd data-field="counted-roster-observations">{{ usageSample.counted_roster_observations }}</dd>
            </template>
            <template v-else-if="draftSample">
              <dt class="text-text-secondary">Counted actions</dt>
              <dd>{{ draftSample.counted_pick_actions }} picks · {{ draftSample.counted_ban_actions }} bans</dd>
            </template>
            <dt class="text-text-secondary">Duplicates collapsed</dt>
            <dd>{{ sample.duplicate_records_ignored }}</dd>
            <dt class="text-text-secondary">Boundaries</dt>
            <dd>
              {{ sample.eligible_series_count }} series ·
              <template v-if="valorantSample">
                maps {{ valorantSample.map_names.join(', ') || 'none' }} ·
              </template>
              <template v-else-if="patchSample">
                patches {{ patchSample.eligible_patches.join(', ') || 'none' }} ·
              </template>
              {{ sample.first_played_on ?? '—' }} to {{ sample.last_played_on ?? '—' }}
            </dd>
          </dl>
          <ul
            v-if="valorantSample?.event_exclusion_reasons.length"
            class="list-disc pl-5 text-text-secondary"
            data-testid="evidence-event-exclusions"
          >
            <li v-for="item in valorantSample.event_exclusion_reasons" :key="item.code">
              <span class="font-mono text-xs">{{ item.code }}</span> ({{ item.game_count }}) — {{ item.description }}
            </li>
          </ul>
          <ul v-if="sample.exclusion_reasons.length" class="list-disc pl-5 text-text-secondary" data-testid="evidence-exclusions">
            <li v-for="item in sample.exclusion_reasons" :key="item.code">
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
          <h3 id="ev-sources" class="font-medium">Source references</h3>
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
