<script setup lang="ts">
import type { NavigationItem } from './navigation'

defineProps<{ items: NavigationItem[]; collapsed?: boolean }>()
</script>

<template>
  <nav aria-label="Primary">
    <ul class="flex flex-col gap-1">
      <li v-for="item in items" :key="item.label">
        <RouterLink
          v-if="item.to"
          :to="item.to"
          class="flex items-center gap-3 rounded-md px-3 py-2 text-sm text-text-secondary hover:bg-elevated hover:text-text"
          :class="collapsed ? 'lg:justify-center lg:px-2' : ''"
          active-class="bg-elevated text-text"
        >
          <component :is="item.icon" class="size-4 shrink-0" aria-hidden="true" />
          <span :class="collapsed ? 'lg:hidden' : ''">{{ item.label }}</span>
        </RouterLink>
        <span
          v-else
          class="flex cursor-not-allowed items-center gap-3 rounded-md px-3 py-2 text-sm text-text-secondary/70"
          :class="collapsed ? 'lg:justify-center lg:px-2' : ''"
          aria-disabled="true"
        >
          <component :is="item.icon" class="size-4 shrink-0" aria-hidden="true" />
          <span :class="collapsed ? 'lg:hidden' : ''">{{ item.label }}</span>
          <span class="ml-auto rounded border px-1.5 text-[10px] uppercase tracking-wide">Planned</span>
        </span>
      </li>
    </ul>
  </nav>
</template>
