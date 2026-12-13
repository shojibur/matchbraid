<script setup lang="ts">
import { computed } from 'vue'

import { agentPortrait, initials } from '@/assets/interactive'

const props = withDefaults(
  defineProps<{ agentId: string; name: string; size?: 'sm' | 'md' | 'lg' }>(),
  { size: 'sm' },
)

const portrait = computed(() => agentPortrait(props.agentId))
const dimension = computed(() =>
  props.size === 'lg' ? 'size-14' : props.size === 'md' ? 'size-10' : 'size-7',
)
</script>

<template>
  <span class="inline-flex min-w-0 items-center gap-2">
    <img
      v-if="portrait"
      :src="portrait"
      alt=""
      aria-hidden="true"
      :class="`${dimension} shrink-0 rounded-lg border border-white/15 bg-elevated object-cover shadow-sm`"
    />
    <span
      v-else
      :class="`${dimension} flex shrink-0 items-center justify-center rounded-lg border border-white/15 bg-gradient-to-br from-red-500/40 to-elevated text-[10px] font-semibold text-white`"
      aria-hidden="true"
      :data-initials="initials(name)"
      class="asset-initials"
    ></span>
    <span class="min-w-0 truncate">{{ name }}</span>
  </span>
</template>
