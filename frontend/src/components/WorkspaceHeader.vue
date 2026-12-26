<script setup lang="ts">
import type { WorkspaceRecord } from '@/api/client'
import { Badge } from '@/components/ui/badge'

import StatusIndicator from './StatusIndicator.vue'
import { formatTimestamp, gameNames, validationPresentation } from './status'

defineProps<{ record: WorkspaceRecord }>()
</script>

<template>
  <header class="flex flex-wrap items-start justify-between gap-4 border-b pb-4">
    <div class="min-w-0">
      <div class="flex flex-wrap items-center gap-2">
        <h1 class="text-2xl font-semibold tracking-tight" data-testid="workspace-title">
          {{ record.spec.workspace.title }}
        </h1>
        <Badge variant="secondary">{{ gameNames[record.spec.workspace.game] }}</Badge>
        <StatusIndicator
          :tone="validationPresentation[record.validation.status].tone"
          :label="validationPresentation[record.validation.status].label"
          data-testid="workspace-validation-status"
        />
      </div>
      <p v-if="record.spec.workspace.description" class="mt-1 text-sm text-text-secondary">
        {{ record.spec.workspace.description }}
      </p>
      <p class="mt-1 font-mono text-xs text-text-secondary">
        revision {{ record.revision }} · {{ record.content_digest.slice(0, 19) }}… · origin
        {{ record.spec.workspace.origin.kind }} · updated {{ formatTimestamp(record.updated_at) }}
      </p>
    </div>
    <div class="flex items-center gap-2"><slot name="actions" /></div>
  </header>
</template>
