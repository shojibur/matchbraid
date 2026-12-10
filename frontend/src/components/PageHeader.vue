<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>

<template>
  <header class="flex flex-wrap items-end justify-between gap-4 border-b pb-4">
    <div>
      <h1 class="text-2xl font-semibold tracking-tight text-text">{{ title }}</h1>
      <p v-if="description" class="mt-1 text-sm text-text-secondary">{{ description }}</p>
    </div>
    <div class="flex items-center gap-2"><slot name="actions" /></div>
  </header>
</template>
