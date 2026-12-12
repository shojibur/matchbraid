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
      <StatusIndicator tone="neutral" :label="`Mode: ${dataset.data_mode}`" />
      <StatusIndicator
        tone="neutral"
        :label="dataset.data_mode === 'grid_metadata' ? 'Event-backed GRID: disabled' : 'Real GRID data: disabled'"
      />
    </div>
    <!-- Coverage is reported as counts of registered capabilities, never as an analytical zero. -->
    <p class="text-sm text-text-secondary">
      {{ coverage.available }} of {{ coverage.registered }} registered capabilities available ·
      {{ coverage.unavailable }} unavailable · {{ coverage.unsupported }} unsupported by source data
    </p>
    <p class="font-mono text-xs text-text-secondary">
      dataset {{ dataset.dataset_version ?? 'none' }} · {{ dataset.reason }} ·
      {{ dataset.data_mode === 'grid_metadata' ? `metadata: ${dataset.metadata_mode.reason}` : `grid: ${dataset.grid_mode.reason}` }}
    </p>
  </div>
</template>
