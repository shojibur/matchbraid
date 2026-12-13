<script setup lang="ts">
defineProps<{ title: string; description?: string; image?: string; badge?: string }>()
</script>

<template>
  <div class="flex flex-col items-start gap-3 rounded-lg border border-dashed p-6">
    <img
      v-if="image"
      :src="image"
      alt=""
      aria-hidden="true"
      class="max-h-28 w-auto max-w-full rounded-md object-contain"
      loading="lazy"
    />
    <div class="flex items-center gap-2">
      <img v-if="badge" :src="badge" alt="" aria-hidden="true" class="size-7 object-contain" />
      <p class="text-sm font-medium text-text">{{ title }}</p>
    </div>
    <p v-if="description" class="text-sm text-text-secondary">{{ description }}</p>
    <slot />
  </div>
</template>
