<script setup lang="ts">
import { computed } from 'vue'

import type { DatasetStatus } from '@/api/client'

import StatusIndicator from './StatusIndicator.vue'
import type { Tone } from './status'

const props = defineProps<{ dataset: DatasetStatus }>()

const statusLabels: Record<DatasetStatus['status'], { tone: Tone; label: string }> = {
  not_configured: { tone: 'neutral', label: 'No dataset configured' },
  not_authorized: { tone: 'warning', label: 'Not authorized' },
  processing: { tone: 'info', label: 'Processing' },
  partial: { tone: 'warning', label: 'Partial coverage' },
  ready: { tone: 'success', label: 'Ready' },
  error: { tone: 'error', label: 'Dataset error' },
}

const presentation = computed(() => statusLabels[props.dataset.status])
const coverage = computed(() => props.dataset.capability_coverage)
</script>

<template>
  <div class="flex flex-col gap-2" data-testid="data-quality">
    <div class="flex flex-wrap items-center gap-2">
      <StatusIndicator :tone="presentation.tone" :label="presentation.label" />
      <StatusIndicator
        tone="neutral"
        :label="dataset.data_mode === 'grid_metadata' ? 'Validated metadata' : 'Demonstration data'"
      />
      <StatusIndicator tone="neutral" label="Real match feed: not connected" />
    </div>
    <!-- Coverage is reported as counts of registered capabilities, never as an analytical zero. -->
    <p class="text-sm text-text-secondary">
      {{ coverage.available }} of {{ coverage.registered }} analyses available ·
      {{ coverage.unavailable }} unavailable · {{ coverage.unsupported }} not supported by the source
    </p>
    <p class="text-xs text-text-secondary">
      {{ dataset.data_mode === 'grid_metadata' ? 'Owner-attested metadata only' : 'Independently authored synthetic fixtures only' }}.
      Counts describe available analyses, not match results.
    </p>
  </div>
</template>
