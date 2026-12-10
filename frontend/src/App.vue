<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

import { useApi } from '@/api/inject'
import AppShell from '@/components/AppShell.vue'
import { useConnectionStore } from '@/stores/connection'

const api = useApi()
const connection = useConnectionStore()
let timer: ReturnType<typeof setInterval> | undefined

onMounted(() => {
  void connection.refresh(api)
  timer = setInterval(() => void connection.refresh(api), 15000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <AppShell>
    <RouterView />
  </AppShell>
</template>
