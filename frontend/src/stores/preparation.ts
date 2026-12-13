import { defineStore } from 'pinia'
import { ref } from 'vue'

import {
  type Api,
  ApiError,
  type BriefUpdateRequest,
  type FindingNoteRequest,
  type PreparationCreateRequest,
  type PreparationSession,
  type PreparationSummary,
  type PreparationUpdateRequest,
  type SaveFindingRequest,
  type WorkspaceLinkRequest,
} from '@/api/client'

function asError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

function summaryOf(session: PreparationSession): PreparationSummary {
  return {
    session_id: session.session_id,
    revision: session.revision,
    data_mode: session.data_mode,
    game: session.game,
    title: session.title,
    our_team: session.our_team,
    opponent: session.opponent,
    planned_match_date: session.planned_match_date,
    best_of: session.best_of,
    status: session.status,
    updated_at: session.updated_at,
    drill_links: session.drill_links,
    strategy_links: session.strategy_links,
  }
}

/** Server state for match preparation. Every action receives the API client from the caller. */
export const usePreparationStore = defineStore('preparation', () => {
  const sessions = ref<PreparationSummary[]>([])
  const current = ref<PreparationSession | null>(null)
  const status = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const error = ref<ApiError | null>(null)

  function upsertSummary(session: PreparationSession): void {
    const summary = summaryOf(session)
    const index = sessions.value.findIndex((item) => item.session_id === session.session_id)
    if (index >= 0) sessions.value[index] = summary
    else sessions.value = [summary, ...sessions.value]
  }

  async function loadSessions(client: Api): Promise<void> {
    status.value = 'loading'
    error.value = null
    try {
      sessions.value = (await client.listPreparations()).items
      status.value = 'ready'
    } catch (caught) {
      error.value = asError(caught)
      status.value = 'error'
    }
  }

  async function openSession(client: Api, id: string): Promise<PreparationSession> {
    status.value = 'loading'
    error.value = null
    try {
      const session = await client.getPreparation(id)
      current.value = session
      upsertSummary(session)
      status.value = 'ready'
      return session
    } catch (caught) {
      error.value = asError(caught)
      status.value = 'error'
      throw caught
    }
  }

  async function createSession(client: Api, body: PreparationCreateRequest): Promise<PreparationSession> {
    const session = await client.createPreparation(body)
    current.value = session
    upsertSummary(session)
    return session
  }

  async function updateSession(
    client: Api,
    id: string,
    body: PreparationUpdateRequest,
  ): Promise<PreparationSession> {
    const session = await client.updatePreparation(id, body)
    current.value = session
    upsertSummary(session)
    return session
  }

  async function deleteSession(client: Api, id: string): Promise<void> {
    await client.deletePreparation(id)
    sessions.value = sessions.value.filter((item) => item.session_id !== id)
    if (current.value?.session_id === id) current.value = null
  }

  async function saveBrief(
    client: Api,
    id: string,
    body: BriefUpdateRequest,
  ): Promise<PreparationSession> {
    const session = await client.updatePreparationBrief(id, body)
    current.value = session
    upsertSummary(session)
    return session
  }

  async function linkWorkspace(
    client: Api,
    id: string,
    body: WorkspaceLinkRequest,
  ): Promise<PreparationSession> {
    const session = await client.linkPreparationWorkspace(id, body.workspace_id, body)
    current.value = session
    upsertSummary(session)
    return session
  }

  async function unlinkWorkspace(
    client: Api,
    id: string,
    linkId: string,
    expectedRevision: number,
  ): Promise<PreparationSession> {
    const session = await client.unlinkPreparationWorkspace(id, linkId, expectedRevision)
    current.value = session
    upsertSummary(session)
    return session
  }

  async function saveFinding(
    client: Api,
    id: string,
    body: SaveFindingRequest,
  ): Promise<PreparationSession> {
    const session = await client.savePreparationFinding(id, body)
    current.value = session
    upsertSummary(session)
    return session
  }

  async function updateFindingNote(
    client: Api,
    id: string,
    findingId: string,
    body: FindingNoteRequest,
  ): Promise<PreparationSession> {
    const session = await client.updatePreparationFinding(id, findingId, body)
    current.value = session
    upsertSummary(session)
    return session
  }

  async function deleteFinding(
    client: Api,
    id: string,
    findingId: string,
    expectedRevision: number,
  ): Promise<PreparationSession> {
    const session = await client.deletePreparationFinding(id, findingId, expectedRevision)
    current.value = session
    upsertSummary(session)
    return session
  }

  return {
    sessions,
    current,
    status,
    error,
    loadSessions,
    openSession,
    createSession,
    updateSession,
    deleteSession,
    saveBrief,
    linkWorkspace,
    unlinkWorkspace,
    saveFinding,
    updateFindingNote,
    deleteFinding,
    // Concise aliases used by callers that already have preparation context.
    list: loadSessions,
    loadSession: openSession,
    saveSession: updateSession,
    open: openSession,
    create: createSession,
    update: updateSession,
    remove: deleteSession,
  }
})