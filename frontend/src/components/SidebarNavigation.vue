<script setup lang="ts">
import type { NavigationItem } from './navigation'

defineProps<{ items: NavigationItem[] }>()
</script>

<template>
  <nav aria-label="Primary">
    <ul class="flex flex-col gap-1">
      <li v-for="item in items" :key="item.label">
        <RouterLink
          v-if="item.to"
          :to="item.to"
          class="flex items-center gap-3 rounded-md px-3 py-2 text-sm text-text-secondary hover:bg-elevated hover:text-text"
          active-class="bg-elevated text-text"
        >
          <component :is="item.icon" class="size-4" aria-hidden="true" />
          {{ item.label }}
        </RouterLink>
        <span
          v-else
          class="flex cursor-not-allowed items-center gap-3 rounded-md px-3 py-2 text-sm text-text-secondary/70"
          aria-disabled="true"
        >
          <component :is="item.icon" class="size-4" aria-hidden="true" />
          {{ item.label }}
          <span class="ml-auto rounded border px-1.5 text-[10px] uppercase tracking-wide">Planned</span>
        </span>
      </li>
    </ul>
  </nav>
</template>
