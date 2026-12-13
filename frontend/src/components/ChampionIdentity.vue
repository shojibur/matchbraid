<script setup lang="ts">
import { computed } from 'vue'

import { championPortrait, initials, roleIcon } from '@/assets/interactive'

const props = withDefaults(
  defineProps<{ championId: string; name: string; role?: string | null; size?: 'sm' | 'md' | 'lg' }>(),
  { role: null, size: 'sm' },
)

const portrait = computed(() => championPortrait(props.championId))
const roleImage = computed(() => (props.role ? roleIcon(props.role) : null))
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
      :class="`${dimension} flex shrink-0 items-center justify-center rounded-lg border border-white/15 bg-gradient-to-br from-brand/40 to-elevated text-[10px] font-semibold text-white`"
      aria-hidden="true"
      :data-initials="initials(name)"
      class="asset-initials"
    ></span>
    <span class="min-w-0">
      <span class="block truncate">{{ name }}</span>
      <span v-if="roleImage" class="mt-0.5 flex items-center gap-1 text-[10px] text-text-secondary">
        <img :src="roleImage" alt="" aria-hidden="true" class="size-3.5 object-contain" />
        {{ role }}
      </span>
    </span>
  </span>
</template>
