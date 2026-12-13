<script setup lang="ts">
import { computed } from 'vue'

import { initials, teamEmblem } from '@/assets/interactive'

const props = withDefaults(
  defineProps<{ teamId?: string | null; name: string; size?: 'sm' | 'md' | 'lg' }>(),
  { teamId: null, size: 'sm' },
)

const emblem = computed(() => teamEmblem(props.teamId ?? props.name))
const dimension = computed(() => (props.size === 'lg' ? 'size-12' : props.size === 'md' ? 'size-9' : 'size-7'))
</script>

<template>
  <span class="inline-flex min-w-0 items-center gap-2">
    <img
      v-if="emblem"
      :src="emblem"
      alt=""
      aria-hidden="true"
      :class="`${dimension} shrink-0 rounded-full border border-white/20 bg-elevated object-cover`"
    />
    <span
      v-else
      :class="`${dimension} flex shrink-0 items-center justify-center rounded-full border border-white/20 bg-gradient-to-br from-brand/40 to-elevated text-[10px] font-semibold text-white`"
      aria-hidden="true"
      :data-initials="initials(name)"
      class="asset-initials"
    ></span>
    <span class="min-w-0 truncate">{{ name }}</span>
  </span>
</template>
