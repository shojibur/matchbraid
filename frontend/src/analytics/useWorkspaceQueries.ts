import { computed, type Ref, ref, shallowRef, watch } from 'vue'

import { type Api, ApiError, type QueryResult, type WorkspaceRecord } from '@/api/client'

export type FilterValues = Record<string, string | null>

/** Server data for one analytical component slot. `result` is only ever the latest current answer. */
export type QueryState =
  | { status: 'loading'; result: null; error: null }
  | { status: 'ready'; result: QueryResult; error: null }
  | { status: 'error'; result: null; error: ApiError }

function defaults(record: WorkspaceRecord): FilterValues {
  return Object.fromEntries(record.spec.shared_filters.map((item) => [item.filter_id, item.default]))
}

function asApiError(caught: unknown): ApiError {
  return caught instanceof ApiError
    ? caught
    : new ApiError({ status: 0, code: 'UNEXPECTED_RESPONSE', message: 'Unexpected client error.' })
}

/**
 * Runs the registered metric of every backend-authorized component and re-runs the targets of
 * declarative `filter.changed -> requery` interactions. Execution authorization comes only from the
 * backend validation (`executable`); the server re-checks it on every query. A per-component request
 * sequence drops responses that arrive after a newer request, so older answers never overwrite newer
 * ones, and a pending or failed request never leaves an old result on screen as if it were current.
 */
export function useWorkspaceQueries(api: Api, record: Ref<WorkspaceRecord | null>) {
  const values = ref<FilterValues>({})
  const states = shallowRef<Record<string, QueryState>>({})
  // Latest request ticket per component. Tickets are globally increasing, so a response from before a
  // workspace reload can never match a newer request for the same component.
  const sequence = new Map<string, number>()
  let tickets = 0

  const executable = computed(() => {
    const current = record.value
    if (!current || !['ready', 'partial'].includes(current.validation.status)) return []
    const authorized = new Set(
      current.validation.components
        .filter((item) => item.status === 'available' && item.executable)
        .map((item) => item.instance_id),
    )
    return current.spec.components.filter((item) => item.metric_id !== null && authorized.has(item.instance_id))
  })

  function setState(instanceId: string, state: QueryState): void {
    states.value = { ...states.value, [instanceId]: state }
  }

  async function run(instanceId: string): Promise<void> {
    const current = record.value
    if (!current || !executable.value.some((item) => item.instance_id === instanceId)) return
    const ticket = ++tickets
    sequence.set(instanceId, ticket)
    setState(instanceId, { status: 'loading', result: null, error: null })
    const filters: FilterValues = {}
    for (const shared of current.spec.shared_filters) {
      if (shared.component_scope.includes(instanceId)) filters[shared.filter_id] = values.value[shared.filter_id] ?? null
    }
    try {
      const result = await api.query({
        workspace_id: current.id,
        revision: current.revision,
        spec_digest: current.content_digest,
        instance_id: instanceId,
        filters,
      })
      if (sequence.get(instanceId) === ticket) setState(instanceId, { status: 'ready', result, error: null })
    } catch (caught) {
      if (sequence.get(instanceId) === ticket) setState(instanceId, { status: 'error', result: null, error: asApiError(caught) })
    }
  }

  function runAll(): Promise<void[]> {
    return Promise.all(executable.value.map((item) => run(item.instance_id)))
  }

  /** Apply a filter change and re-run only the declared requery targets of that filter. */
  function setFilter(filterId: string, value: string | null): Promise<void[]> {
    values.value = { ...values.value, [filterId]: value }
    const targets = new Set<string>()
    for (const interaction of record.value?.spec.interactions ?? []) {
      if (interaction.source_filter_id === filterId && interaction.event === 'filter.changed' && interaction.action === 'requery') {
        interaction.targets.forEach((target) => targets.add(target))
      }
    }
    return Promise.all([...targets].map((target) => run(target)))
  }

  /** Restore the saved spec defaults and re-run every authorized component. */
  function reset(): Promise<void[]> {
    values.value = record.value ? defaults(record.value) : {}
    return runAll()
  }

  watch(
    record,
    (current) => {
      sequence.clear() // invalidates every in-flight response for the previous record
      states.value = {}
      values.value = current ? defaults(current) : {}
      if (current) void runAll()
    },
    { immediate: true },
  )

  const dirty = computed(() => {
    const current = record.value
    if (!current) return false
    const saved = defaults(current)
    return Object.keys(saved).some((key) => saved[key] !== (values.value[key] ?? null))
  })

  return { values, states, executable, setFilter, reset, runAll, dirty }
}
