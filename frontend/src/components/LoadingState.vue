<script setup lang="ts">
import { LoaderCircle } from '@lucide/vue'

defineProps<{ label: string }>()
</script>

<template>
  <div role="status" aria-live="polite" class="flex items-center gap-2 p-4 text-sm text-text-secondary">
    <LoaderCircle class="size-4 animate-spin" aria-hidden="true" />
    <span>{{ label }}</span>
  </div>
</template>
