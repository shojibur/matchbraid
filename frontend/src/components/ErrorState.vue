<script setup lang="ts">
import { CircleX } from '@lucide/vue'

import type { ApiError } from '@/api/client'
import { Button } from '@/components/ui/button'

defineProps<{ title: string; error?: ApiError | null; retry?: () => void }>()
</script>

<template>
  <div role="alert" class="flex flex-col items-start gap-2 rounded-lg border border-error/40 bg-error/5 p-4">
    <p class="flex items-center gap-2 text-sm font-medium text-error">
      <CircleX class="size-4" aria-hidden="true" />
      {{ title }}
    </p>
    <p v-if="error" class="text-sm text-text-secondary">{{ error.message }}</p>
    <p v-if="error" class="font-mono text-xs text-text-secondary">
      {{ error.code }}<template v-if="error.requestId"> · request {{ error.requestId }}</template>
    </p>
    <slot />
    <Button v-if="retry" variant="outline" size="sm" @click="retry">Retry</Button>
  </div>
</template>
