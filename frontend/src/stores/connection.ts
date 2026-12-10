import { defineStore } from 'pinia'
import { ref } from 'vue'

import type { Api, SystemStatus } from '@/api/client'

export type ConnectionState = 'checking' | 'online' | 'offline'

/** Application-wide API connection and runtime mode status shown in the shell. */
export const useConnectionStore = defineStore('connection', () => {
  const state = ref<ConnectionState>('checking')
  const system = ref<SystemStatus | null>(null)

  async function refresh(client: Api): Promise<void> {
    try {
      await client.health()
      system.value = await client.systemStatus()
      state.value = 'online'
    } catch {
      system.value = null
      state.value = 'offline'
    }
  }

  return { state, system, refresh }
})
