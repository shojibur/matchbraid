<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { blankSpec, cloneSpec } from '@/builder/spec'
import { ApiError, type WorkspaceRecord, type WorkspaceSpec } from '@/api/client'
import { useApi } from '@/api/inject'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/LoadingState.vue'
import PageHero from '@/components/hero/PageHero.vue'
import WorkspaceBuilder from '@/components/builder/WorkspaceBuilder.vue'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ id?: string }>()
const api = useApi()
const router = useRouter()
const ui = useUiStore()

const status = ref<'loading' | 'ready' | 'error'>('loading')
const loadError = ref<ApiError | null>(null)
const spec = ref<WorkspaceSpec>(blankSpec(ui.selectedGame))
const savedRecord = ref<WorkspaceRecord | null>(null)

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

async function load(): Promise<void> {
  status.value = 'loading'
  loadError.value = null
  try {
    if (props.id) {
      const record = await api.getWorkspace(props.id)
      savedRecord.value = record
      spec.value = cloneSpec(record.spec)
    } else {
      savedRecord.value = null
      spec.value = blankSpec(ui.selectedGame)
    }
    status.value = 'ready'
  } catch (caught) {
    loadError.value = asError(caught)
    status.value = 'error'
  }
}

watch(() => props.id, load, { immediate: true })

watch(
  () => ui.selectedGame,
  (nextGame) => {
    if (!props.id) {
      savedRecord.value = null
      spec.value = blankSpec(nextGame)
    }
  },
)

function onSaved(record: WorkspaceRecord): void {
  savedRecord.value = record
  spec.value = cloneSpec(record.spec)
  if (props.id !== record.id) {
    void router.replace({ name: 'builder-edit', params: { id: record.id } })
  }
}

function onSavedCopy(record: WorkspaceRecord): void {
  void router.push({ name: 'builder-edit', params: { id: record.id } })
}
</script>

<template>
  <LoadingState v-if="status === 'loading'" label="Opening visual builder" />
  <ErrorState
    v-else-if="status === 'error'"
    title="The visual builder could not be opened"
    :error="loadError"
    :retry="load"
  />
  <div v-else class="flex flex-col gap-6">
    <PageHero
      image="/assets/matchbraid/braid-studio.webp"
      position="center center"
      eyebrow="Visual composition"
      title="Visual workspace builder"
      :description="
        savedRecord
          ? 'Edit the saved workspace visually. Save writes a new revision; Save as reusable copy creates a new workspace.'
          : 'Create a blank workspace, start from a predefined tool, or configure registered components without AI.'
      "
    />
    <WorkspaceBuilder
      v-model="spec"
      :saved-record="savedRecord"
      @saved="onSaved"
      @saved-copy="onSavedCopy"
    />
  </div>
</template>
