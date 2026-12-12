import { describe, expect, it } from 'vitest'

import { ApiError, createApi } from '@/api/client'

import {
  coachBriefFixture,
  envelope,
  errorEnvelope,
  fakeApi,
  json,
  preparationSessionFixture,
  savedFindingFixture,
  syntheticSpec,
} from './support/fakeBackend'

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


describe('Match Preparation API client', () => {
  it('uses the preparation contract for sessions, briefs, workspace links, and findings', async () => {
    const session = preparationSessionFixture()
    const brief = coachBriefFixture({ title: 'Saved brief' })
    const finding = savedFindingFixture()
    const { api, calls } = fakeApi({
      'GET /api/v1/match-preparations': () => envelope({ items: [] }),
      'POST /api/v1/match-preparations': () => envelope(session, 201),
      'GET /api/v1/match-preparations/*': () => envelope(session),
      'PATCH /api/v1/match-preparations/*': () => envelope(session),
      'DELETE /api/v1/match-preparations/*': () => envelope({ deleted: true }),
      'GET /api/v1/match-preparations/*/brief': () => envelope(session),
      'PUT /api/v1/match-preparations/*/brief': () => envelope(session),
      'PUT /api/v1/match-preparations/*/workspaces/*': () => envelope(session),
      'DELETE /api/v1/match-preparations/*/links/*': () => envelope(session),
      'POST /api/v1/match-preparations/*/findings': () => envelope(session),
      'PATCH /api/v1/match-preparations/*/findings/*': () => envelope(session),
      'DELETE /api/v1/match-preparations/*/findings/*': () => envelope(session),
    })
    const id = session.session_id
    const workspaceId = 'a'.repeat(32)
    const findingId = finding.finding_id

    await api.listPreparations()
    await api.createPreparation({
      game: 'lol',
      our_team: 'Us',
      opponent: 'Them',
      planned_match_date: '2026-02-01',
      best_of: 3,
      title: 'Prep',
      coach_notes: '',
      historical_period: 'Unavailable',
      tournament_context: 'Unavailable',
      objectives: [],
    })
    await api.getPreparation(id)
    await api.updatePreparation(id, { expected_revision: 2, title: 'Updated' })
    await api.getPreparationBrief(id)
    await api.updatePreparationBrief(id, { expected_revision: 2, brief })
    await api.linkPreparationWorkspace(id, workspaceId, {
      expected_revision: 2,
      workspace_id: workspaceId,
      role: 'draft',
      scenario_id: 'baseline',
    })
    await api.unlinkPreparationWorkspace(id, 'b'.repeat(32), 3)
    await api.savePreparationFinding(id, {
      expected_revision: 3,
      evidence_ref: 'ev_syntheticfinding1',
      workspace_id: workspaceId,
      instance_id: 'usage-table',
      note: 'Note',
    })
    await api.updatePreparationFinding(id, findingId, { expected_revision: 4, note: 'Edited' })
    await api.deletePreparationFinding(id, findingId, 5)
    await api.deletePreparation(id)

    const linkCall = calls.find((call) => call.method === 'PUT' && call.url.includes('/workspaces/'))!
    expect(new URL(linkCall.url).pathname).toBe(`/api/v1/match-preparations/${id}/workspaces/${workspaceId}`)
    expect(await linkCall.clone().json()).toMatchObject({ expected_revision: 2, workspace_id: workspaceId, role: 'draft' })

    const unlink = calls.find((call) => call.method === 'DELETE' && call.url.includes('/links/'))!
    expect(new URL(unlink.url).searchParams.get('expected_revision')).toBe('3')

    const saved = calls.find((call) => call.method === 'POST' && call.url.endsWith('/findings'))!
    expect(await saved.clone().json()).toEqual({
      expected_revision: 3,
      evidence_ref: 'ev_syntheticfinding1',
      workspace_id: workspaceId,
      instance_id: 'usage-table',
      note: 'Note',
    })

    const deleted = calls.find((call) => call.method === 'DELETE' && call.url.includes('/findings/'))!
    expect(new URL(deleted.url).searchParams.get('expected_revision')).toBe('5')
  })
})
