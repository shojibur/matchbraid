<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>

<template>
  <div class="flex flex-col items-start gap-2 rounded-lg border border-dashed p-6">
    <p class="text-sm font-medium text-text">{{ title }}</p>
    <p v-if="description" class="text-sm text-text-secondary">{{ description }}</p>
    <slot />
  </div>
</template>
