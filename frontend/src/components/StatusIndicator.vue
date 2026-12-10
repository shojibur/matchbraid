<script setup lang="ts">
import { CircleCheck, CircleDashed, CircleX, Info, TriangleAlert } from '@lucide/vue'
import { computed } from 'vue'

import type { Tone } from './status'

const props = defineProps<{ tone: Tone; label: string }>()

// Every status pairs an icon and a text label with its color (never color alone).
const icon = computed(
  () => ({ success: CircleCheck, warning: TriangleAlert, error: CircleX, info: Info, neutral: CircleDashed })[props.tone],
)
const toneClass = computed(
  () =>
    ({
      success: 'text-success border-success/40 bg-success/10',
      warning: 'text-warning border-warning/40 bg-warning/10',
      error: 'text-error border-error/40 bg-error/10',
      info: 'text-info border-info/40 bg-info/10',
      neutral: 'text-text-secondary border-border bg-elevated',
    })[props.tone],
)
</script>

<template>
  <span
    class="inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium"
    :class="toneClass"
    :data-tone="tone"
  >
    <component :is="icon" class="size-3.5 shrink-0" aria-hidden="true" />
    <span>{{ label }}</span>
  </span>
</template>
