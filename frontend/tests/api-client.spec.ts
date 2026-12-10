import { describe, expect, it } from 'vitest'

import { ApiError, createApi } from '@/api/client'

import { envelope, errorEnvelope, fakeApi, json, syntheticSpec } from './support/fakeBackend'

describe('API client', () => {
  it('unwraps success envelopes into typed data', async () => {
    const { api } = fakeApi({ 'GET /api/v1/health': () => envelope({ status: 'ok' }) })
    await expect(api.health()).resolves.toEqual({ status: 'ok' })
  })

  it('normalizes typed server error envelopes', async () => {
    const issues = [{ code: 'LAYOUT_OUT_OF_BOUNDS', severity: 'error', field_path: 'components[0].position', reference_id: null, message: 'x' }]
    const { api } = fakeApi({
      'POST /api/v1/workspaces': () => errorEnvelope('WORKSPACE_SPEC_INVALID', 'Invalid spec', 422, issues),
    })
    const error = await api.createWorkspace(syntheticSpec).catch((caught: unknown) => caught)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 422, code: 'WORKSPACE_SPEC_INVALID', requestId: 'synthetic-request-2' })
    expect((error as ApiError).issues).toHaveLength(1)
  })

  it('reports network failures as a distinct retryable category', async () => {
    const api = createApi({
      baseUrl: 'http://synthetic.test',
      fetch: (() => Promise.reject(new TypeError('offline'))) as typeof fetch,
    })
    await expect(api.health()).rejects.toMatchObject({ code: 'NETWORK_UNAVAILABLE', status: 0, retryable: true })
  })

  it('rejects non-envelope responses instead of trusting them', async () => {
    const { api } = fakeApi({ 'GET /api/v1/health': () => json({ status: 'ok' }) })
    await expect(api.health()).rejects.toMatchObject({ code: 'UNEXPECTED_RESPONSE' })
    const { api: htmlApi } = fakeApi({
      'GET /api/v1/health': () => new Response('<html>proxy error</html>', { status: 502 }),
    })
    await expect(htmlApi.health()).rejects.toMatchObject({ code: 'UNEXPECTED_RESPONSE', status: 502 })
  })

  it('sends optimistic revision and game filters as typed query parameters', async () => {
    const { api, calls } = fakeApi({
      'PUT /api/v1/workspaces/abc': () => envelope({}),
      'GET /api/v1/workspaces': () => envelope({ items: [], next_cursor: null }),
    })
    await api.updateWorkspace('abc', 3, syntheticSpec)
    await api.listWorkspaces({ game: 'valorant' })
    expect(new URL(calls[0]!.url).searchParams.get('expected_revision')).toBe('3')
    expect(await calls[0]!.json()).toEqual(syntheticSpec)
    expect(new URL(calls[1]!.url).searchParams.get('game')).toBe('valorant')
  })

  it('sends arbitrary candidate JSON to the server validator unchanged', async () => {
    const { api, calls } = fakeApi({ 'POST /api/v1/workspaces/validate': () => envelope({ status: 'invalid' }) })
    await api.validateWorkspace({ schema_version: 2 })
    expect(await calls[0]!.json()).toEqual({ schema_version: 2 })
  })
})
