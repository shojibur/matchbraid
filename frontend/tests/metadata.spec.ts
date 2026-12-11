import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { QueryRequest } from '@/api/client'
import { apiKey } from '@/api/inject'
import DataTable from '@/components/analytics/DataTable.vue'
import DistributionChart from '@/components/analytics/DistributionChart.vue'
import EvidenceDrawer from '@/components/analytics/EvidenceDrawer.vue'

import { envelope, evidenceFor, fakeApi, metadataQueryResultFor, metadataUsageSpec } from './support/fakeBackend'

const instance = metadataUsageSpec.components[0]!
const request: QueryRequest = {
  workspace_id: 'a'.repeat(32),
  revision: 1,
  spec_digest: 'sha256:' + 'c'.repeat(64),
  instance_id: 'usage-chart',
  filters: { opponent: null, patch: null },
}

function state() {
  return { status: 'ready' as const, result: metadataQueryResultFor(request), error: null }
}

describe('metadata observed champion usage rendering', () => {
  it('renders Team, Champion, and Observed games without pick/ban columns', () => {
    const wrapper = mount(DataTable, { props: { instance, state: state() } })
    const table = wrapper.get('[data-testid="data-table"]')
    expect(table.attributes('data-result-kind')).toBe('lol.metadata.observed-champion-usage')
    expect(table.text()).toContain('Team')
    expect(table.text()).toContain('Champion')
    expect(table.text()).toContain('Observed games')
    expect(table.text()).not.toContain('Picks')
    expect(table.text()).not.toContain('Bans')

    const row = table.get('[data-team-id="syn-aurora"][data-champion-id="syn-ch-01"]')
    expect(row.text()).toContain('Aurora (synthetic)')
    expect(row.text()).toContain('Aegis (synthetic)')
    expect(row.get('[data-column="observed_game"]').text()).toBe('4')
    expect(wrapper.get('[data-testid="sample-summary"]').text()).toContain('roster observations counted')
    expect(wrapper.get('[data-testid="sample-summary"]').text()).not.toContain('picks and')
  })

  it('charts observed games per team/champion with composite keys and no pick/ban series', () => {
    const wrapper = mount(DistributionChart, { props: { instance, state: state() } })
    const chart = wrapper.get('[data-testid="distribution-chart"]')
    expect(chart.attributes('data-result-kind')).toBe('lol.metadata.observed-champion-usage')
    expect(chart.text()).toContain('Observed games')
    expect(chart.text()).not.toContain('Picks')
    expect(chart.text()).not.toContain('Bans')
    const row = chart.get('[data-team-id="syn-aurora"][data-champion-id="syn-ch-01"]')
    expect(row.get('[data-series="observed_game"]').text()).toBe('Observed games 4')
  })

  it('renders the metadata evidence sample and limitations', async () => {
    const result = metadataQueryResultFor(request)
    const { api } = fakeApi({ 'GET /api/v1/evidence/*': () => envelope(evidenceFor(result)) })
    const wrapper = mount(EvidenceDrawer, {
      props: { evidenceRef: result.evidence_ref },
      global: { provide: { [apiKey]: api } },
    })
    await flushPromises()
    const drawer = wrapper.get('[data-testid="evidence-drawer"]')
    expect(drawer.get('[data-testid="evidence-classification"]').text()).toBe('Verified derived calculation')
    expect(drawer.get('[data-field="counted-roster-observations"]').text()).toBe('6')
    expect(drawer.text()).not.toContain('Counted actions')
    expect(drawer.text()).toContain('Historical bans and draft order are unavailable.')
    expect(drawer.text()).toContain('Source references')
    expect(drawer.text()).not.toContain('Synthetic source references')
  })
})
