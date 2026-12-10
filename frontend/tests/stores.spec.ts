import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { useConnectionStore } from '@/stores/connection'
import { useUiStore } from '@/stores/ui'

import { envelope, errorEnvelope, fakeApi } from './support/fakeBackend'

const systemStatus = {
  version: '0.1.0',
  data_mode: 'synthetic',
  synthetic_mode: { status: 'enabled', reason: 'default_development_mode' },
  grid_mode: { status: 'disabled', reason: 'real_data_validation_gate_not_passed' },
  runtime_ai: { status: 'disabled', reason: 'runtime_ai_disabled_by_default' },
  registry_version: 'm1.1',
}

describe('application state', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('connection store reflects the reported API runtime status', async () => {
    const { api } = fakeApi({
      'GET /api/v1/health': () => envelope({ status: 'ok' }),
      'GET /api/v1/system/status': () => envelope(systemStatus),
    })
    const store = useConnectionStore()
    expect(store.state).toBe('checking')
    await store.refresh(api)
    expect(store.state).toBe('online')
    expect(store.system?.runtime_ai.status).toBe('disabled')
  })

  it('connection store goes offline and drops stale status when the API fails', async () => {
    const store = useConnectionStore()
    const { api: online } = fakeApi({
      'GET /api/v1/health': () => envelope({ status: 'ok' }),
      'GET /api/v1/system/status': () => envelope(systemStatus),
    })
    await store.refresh(online)
    const { api: offline } = fakeApi({ 'GET /api/v1/health': () => errorEnvelope('INTERNAL_ERROR', 'x', 500) })
    await store.refresh(offline)
    expect(store.state).toBe('offline')
    expect(store.system).toBeNull()
  })

  it('ui store holds only transient selection state', () => {
    const store = useUiStore()
    expect(store.selectedGame).toBe('lol')
    store.selectGame('valorant')
    expect(store.selectedGame).toBe('valorant')
  })
})
