import { type Ref, ref, shallowRef } from 'vue'

import { ApiError } from '@/api/client'

export type AsyncStatus = 'loading' | 'ready' | 'error'

/** Per-view server data with explicit loading/error states (server data stays out of Pinia). */
export function useAsync<T>(load: () => Promise<T>) {
  const status = ref<AsyncStatus>('loading')
  const data = shallowRef<T | null>(null) as Ref<T | null>
  const error = shallowRef<ApiError | null>(null)

  async function reload(): Promise<void> {
    status.value = 'loading'
    error.value = null
    try {
      data.value = await load()
      status.value = 'ready'
    } catch (caught) {
      error.value =
        caught instanceof ApiError
          ? caught
          : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
      status.value = 'error'
    }
  }

  void reload()
  return { status, data, error, reload }
}
