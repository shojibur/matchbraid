import { expect, type Page, test } from '@playwright/test'

// Every request the browser makes must stay on loopback (no external hosts, no AI provider).
function trackRequests(page: Page): string[] {
  const hosts: string[] = []
  page.on('request', (request) => hosts.push(new URL(request.url()).hostname))
  return hosts
}

test('synthetic-mode Command Center reports real API status with AI disabled', async ({ page, request }, testInfo) => {
  const hosts = trackRequests(page)
  await page.goto('/')

  await expect(page.getByTestId('synthetic-mode-banner')).toContainText('Synthetic mode')
  await expect(page.getByText('API connected')).toBeVisible()
  await expect(page.getByTestId('runtime-ai-status')).toHaveText('Runtime AI: disabled')
  // Two synthetic metrics and the deterministic draft rules are available, so coverage is partial.
  await expect(page.getByTestId('data-quality')).toContainText('Partial coverage')
  await expect(page.getByTestId('data-quality')).toContainText('11 of 29 registered capabilities available')
  await expect(page.getByTestId('data-quality')).toContainText('Real GRID data: disabled')
  await expect(page.getByRole('link', { name: 'Home' })).toBeVisible()
  await expect(page.getByText('Planned').first()).toBeVisible()

  const status = await (await request.get('/api/v1/system/status')).json()
  expect(status.data.runtime_ai.status).toBe('disabled')
  expect(status.data.grid_mode.status).toBe('disabled')

  await page.screenshot({ path: testInfo.outputPath('command-center.png'), fullPage: true })
  expect(new Set(hosts)).toEqual(new Set(['127.0.0.1']))
})

test('create, save, reopen, and reject an invalid synthetic workspace', async ({ page }) => {
  const hosts = trackRequests(page)
  await page.goto('/')

  await page.getByTestId('tool-select').selectOption('lol-opponent-pick-ban-explorer')
  await page.getByTestId('title-input').fill('E2E Synthetic Opponent Review')
  await page.getByTestId('create-workspace').click()

  await expect(page).toHaveURL(/\/workspaces\/[a-f0-9]{32}$/)
  await expect(page.getByTestId('workspace-title')).toHaveText('E2E Synthetic Opponent Review')
  await expect(page.getByTestId('workspace-validation-status')).toHaveText('Ready')
  const slots = page.locator('[data-instance-id]')
  await expect(slots).toHaveCount(2)
  await expect(slots.first()).toHaveAttribute('data-state', 'available')
  await expect(page.getByText('revision 1', { exact: false })).toBeVisible()
  const workspaceUrl = page.url()

  // Reopen after a full reload: state comes back from SQLite, not the browser.
  await page.reload()
  await expect(page.getByTestId('workspace-title')).toHaveText('E2E Synthetic Opponent Review')

  // The saved workspace is listed on the Command Center and opens from there.
  await page.getByRole('link', { name: 'Home' }).click()
  await page.getByTestId('workspace-list').getByRole('link', { name: 'E2E Synthetic Opponent Review' }).click()
  await expect(page).toHaveURL(workspaceUrl)

  // Invalid configuration is rejected and not saved.
  await page.getByTestId('tab-specification').click()
  const editor = page.getByTestId('spec-editor')
  const original = await editor.inputValue()
  const spec = JSON.parse(original)
  spec.layout.columns = 4
  await editor.fill(JSON.stringify(spec, null, 2))
  await page.getByTestId('save-spec').click()
  const validation = page.getByTestId('draft-validation')
  await expect(validation).toContainText('Invalid configuration')
  await expect(validation).toContainText('LAYOUT_OUT_OF_BOUNDS')
  await expect(page.getByTestId('saved-message')).toHaveCount(0)

  await editor.fill('{ not json')
  await page.getByTestId('validate-spec').click()
  await expect(page.getByTestId('editor-error')).toHaveText('The specification is not valid JSON.')

  // A valid edit saves as a new revision and survives a reload.
  spec.layout.columns = 12
  spec.workspace.title = 'E2E Synthetic Opponent Review (edited)'
  await editor.fill(JSON.stringify(spec, null, 2))
  await page.getByTestId('save-spec').click()
  await expect(page.getByTestId('saved-message')).toHaveText('Saved as revision 2.')
  await page.reload()
  await expect(page.getByTestId('workspace-title')).toHaveText('E2E Synthetic Opponent Review (edited)')

  expect(new Set(hosts)).toEqual(new Set(['127.0.0.1']))
})

// Expected values are derived by hand from the independently authored synthetic fixture
// (backend/src/matchbraid/analytics/synthetic_lol_draft.py); they describe no real team.
test('LoL Opponent Pick & Ban Explorer runs end to end on synthetic data', async ({ page, request }, testInfo) => {
  const hosts = trackRequests(page)
  await page.goto('/')
  await expect(page.getByTestId('runtime-ai-status')).toHaveText('Runtime AI: disabled')

  await page.getByTestId('tool-select').selectOption('lol-opponent-pick-ban-explorer')
  await page.getByTestId('title-input').fill('E2E Pick Ban Explorer')
  await page.getByTestId('create-workspace').click()
  await expect(page).toHaveURL(/\/workspaces\/[a-f0-9]{32}$/)
  const workspaceUrl = page.url()

  const chart = page.getByTestId('distribution-chart')
  const table = page.getByTestId('data-table')
  const summaries = page.getByTestId('sample-summary')
  await expect(summaries).toHaveCount(2)
  await expect(summaries.first()).toContainText('9 eligible of 17 games in scope (8 excluded) · 90 picks and 60 bans counted')
  await expect(summaries.nth(1)).toHaveText(await summaries.first().innerText())

  await page.getByTestId('filter-opponent').selectOption('syn-aurora')
  await expect(summaries.first()).toContainText('6 eligible of 11 games in scope (5 excluded) · 30 picks and 21 bans counted')
  await expect(summaries.nth(1)).toContainText('6 eligible of 11 games in scope')
  const nova = 'syn-ch-14' // "Nova (synthetic)": banned by Aurora in all six eligible games
  await expect(chart.locator(`[data-champion-id="${nova}"] [data-series="ban"]`)).toHaveText('Bans 6')
  await expect(table.locator(`[data-champion-id="${nova}"] [data-column="ban"]`)).toHaveText('6')
  await expect(table.locator(`[data-champion-id="${nova}"] [data-column="pick"]`)).toHaveText('0')

  await page.getByTestId('filter-patch').selectOption('syn-1.2')
  await expect(summaries.first()).toContainText('3 eligible of 4 games in scope (1 excluded) · 15 picks and 10 bans counted')
  await expect(summaries.nth(1)).toContainText('3 eligible of 4 games in scope (1 excluded)')
  await expect(table.locator(`[data-champion-id="${nova}"] [data-column="ban"]`)).toHaveText('3')

  await page.getByTestId('evidence-button-draft-counts').click()
  const drawer = page.getByTestId('evidence-drawer')
  await expect(drawer).toBeVisible()
  await expect(drawer.locator('[data-filter-id="opponent"]')).toHaveText('Aurora (synthetic)')
  await expect(drawer.locator('[data-filter-id="patch"]')).toHaveText('syn-1.2')
  await expect(drawer.locator('[data-field="eligible"]')).toHaveText('3')
  await expect(drawer.locator('[data-field="excluded"]')).toHaveText('1')
  await expect(drawer.getByTestId('evidence-classification')).toHaveText('Verified derived calculation')
  await expect(drawer).toContainText('Synthetic data')
  await expect(drawer.getByTestId('evidence-exclusions')).toContainText('conflicting_duplicate_action')
  await expect(drawer.getByTestId('evidence-sources')).toContainText('synthetic://lol-draft/v1/games/')
  await page.screenshot({ path: testInfo.outputPath('pick-ban-explorer.png'), fullPage: true })
  await drawer.getByTestId('close-evidence').click()
  await expect(drawer).toHaveCount(0)

  await page.getByTestId('save-filters').click()
  await expect(page.getByTestId('filters-saved')).toHaveText('Filters saved as revision 2.')

  // Reopen from SQLite: the saved filters become the defaults and the components re-run.
  await page.goto('/')
  await page.getByTestId('workspace-list').getByRole('link', { name: 'E2E Pick Ban Explorer' }).click()
  await expect(page).toHaveURL(workspaceUrl)
  await expect(page.getByTestId('filter-opponent')).toHaveValue('syn-aurora')
  await expect(page.getByTestId('filter-patch')).toHaveValue('syn-1.2')
  await expect(summaries.first()).toContainText('3 eligible of 4 games in scope (1 excluded)')

  await page.getByTestId('reset-filters').click()
  await expect(page.getByTestId('filter-opponent')).toHaveValue('syn-aurora')
  await page.getByTestId('filter-opponent').selectOption('')
  await page.getByTestId('filter-patch').selectOption('')
  await expect(summaries.first()).toContainText('9 eligible of 17 games in scope')

  const status = await (await request.get('/api/v1/system/status')).json()
  expect(status.data.runtime_ai.status).toBe('disabled')
  expect(status.data.grid_mode.status).toBe('disabled')
  expect(new Set(hosts)).toEqual(new Set(['127.0.0.1']))
})


test('Fearless Draft Lab plans games, applies restrictions, saves, and reopens', async ({ page }, testInfo) => {
  const hosts = trackRequests(page)
  await page.goto('/')

  await page.getByTestId('tool-select').selectOption('fearless-draft-lab')
  await page.getByTestId('title-input').fill('E2E Fearless Draft Plan')
  await page.getByTestId('create-workspace').click()
  await expect(page).toHaveURL(/\/workspaces\/[a-f0-9]{32}$/)
  await expect(page.getByTestId('workspace-validation-status')).toHaveText('Ready')

  await expect(page.getByTestId('draft-board')).toBeVisible()
  await expect(page.getByTestId('draft-validation-summary')).toBeVisible()
  await expect(page.getByTestId('draft-game-tab-game-1')).toBeVisible()
  await expect(page.getByTestId('draft-game-tab-game-3')).toBeVisible()
  await expect(page.getByTestId('draft-profile')).toContainText('2025 First Stand Tournament only')
  await expect(page.getByTestId('draft-profile-source')).toHaveAttribute(
    'href',
    'https://lolesports.com/en-AU/news/fst-2025-primer',
  )

  // Game 1: a pick and a standard ban. These are coach-authored hypothetical inputs.
  await page.getByTestId('draft-add-champion').selectOption('synthetic-fearless-01')
  await page.getByTestId('draft-add-role').selectOption('top')
  await page.getByTestId('draft-add-selection').click()
  await expect(page.getByTestId('draft-picks-coach-team-a')).toContainText('Aster (synthetic)')

  await page.getByTestId('draft-add-team').selectOption('coach-team-b')
  await page.getByTestId('draft-add-action').selectOption('ban')
  await page.getByTestId('draft-add-champion').selectOption('synthetic-fearless-02')
  await page.getByTestId('draft-add-selection').click()
  await expect(page.getByTestId('draft-bans-coach-team-b')).toContainText('Bastion (synthetic)')

  // Game 2 sees the earlier hypothetical pick as a projected Fearless lock.
  await page.getByTestId('draft-game-tab-game-2').click()
  await expect(page.getByTestId('draft-projected-locks')).toContainText('Aster (synthetic)')
  await expect(page.getByTestId('draft-confirmed-locks')).toContainText('None.')

  await page.getByTestId('draft-add-team').selectOption('coach-team-b')
  await page.getByTestId('draft-add-action').selectOption('pick')
  await page.getByTestId('draft-add-champion').selectOption('synthetic-fearless-01')
  await page.getByTestId('draft-add-role').selectOption('middle')
  await page.getByTestId('draft-add-selection').click()
  await expect(page.getByTestId('draft-command-issues')).toContainText('projected_fearless_champion_unavailable')
  await expect(page.getByTestId('draft-picks-coach-team-b')).toContainText('No picks.')

  // A coach-authored pool is labeled as such and is depleted by the projected lock.
  await page.getByTestId('pool-team').selectOption('coach-team-a')
  await page.getByTestId('pool-role').selectOption('top')
  await page.getByTestId('pool-champions').selectOption(['synthetic-fearless-01'])
  await page.getByTestId('pool-save').click()
  const pool = page.getByTestId('draft-pool-coach-team-a-top')
  await expect(pool).toContainText('Aster (synthetic)')
  await expect(page.getByTestId('draft-pool-status-coach-team-a-top')).toHaveText('Depleted')

  await page.getByTestId('save-scenario').click()
  await expect(page.getByTestId('scenario-saved')).toHaveText('Scenario saved as revision 2.')
  await page.reload()
  await expect(page.getByTestId('draft-picks-coach-team-a')).toContainText('Aster (synthetic)')
  await page.getByTestId('draft-game-tab-game-2').click()
  await expect(page.getByTestId('draft-projected-locks')).toContainText('Aster (synthetic)')
  await expect(page.getByTestId('draft-game-status')).toContainText('Hypothetical')
  await expect(page.getByTestId('draft-pool-coach-team-a-top')).toContainText('Aster (synthetic)')

  await page.getByTestId('draft-evidence-button').click()
  const drawer = page.getByTestId('evidence-drawer')
  await expect(drawer).toBeVisible()
  await expect(drawer.getByTestId('evidence-classification')).toHaveText('Hypothetical scenario')
  await expect(drawer.getByTestId('evidence-rule-context')).toContainText('lol-fst-2025-fearless-v1')
  await expect(drawer.getByTestId('evidence-scenario-digest')).toContainText('sha256:')
  await expect(drawer).toContainText('Synthetic data')
  await page.screenshot({ path: testInfo.outputPath('fearless-draft-lab.png'), fullPage: true })
  await drawer.getByTestId('close-evidence').click()
  await expect(drawer).toHaveCount(0)

  expect(new Set(hosts)).toEqual(new Set(['127.0.0.1']))
})

test('metadata champion usage renders team/champion rows and evidence', async ({ page, request }, testInfo) => {
  const hosts = trackRequests(page)
  await page.goto('/')

  await page.getByTestId('tool-select').selectOption('lol-metadata-usage-explorer')
  await page.getByTestId('title-input').fill('E2E Metadata Usage')
  await page.getByTestId('create-workspace').click()
  await expect(page).toHaveURL(/\/workspaces\/[a-f0-9]{32}$/)
  await expect(page.getByTestId('workspace-validation-status')).toHaveText('Ready')

  const workspaceId = page.url().split('/').pop()!
  const workspace = await (await request.get(`/api/v1/workspaces/${workspaceId}`)).json()
  const queryResponse = await request.post('/api/v1/queries', {
    data: {
      workspace_id: workspaceId,
      revision: workspace.data.revision,
      spec_digest: workspace.data.content_digest,
      instance_id: 'usage-table',
      filters: {},
    },
  })
  const query = await queryResponse.json()
  expect(query.data.result.kind).toBe('lol.metadata.observed-champion-usage')
  expect(query.data.result.series).toEqual(['observed_game'])
  const expected = query.data.result.rows[0]

  const table = page.getByTestId('data-table')
  await expect(table).toBeVisible()
  await expect(table).toContainText('Team')
  await expect(table).toContainText('Champion')
  await expect(table).toContainText('Observed games')
  await expect(table).not.toContainText('Picks')
  await expect(table).not.toContainText('Bans')

  const row = table.locator(`[data-team-id="${expected.team_id}"][data-champion-id="${expected.champion_id}"]`)
  await expect(row).toContainText(expected.team_name)
  await expect(row).toContainText(expected.champion_name)
  await expect(row.locator('[data-column="observed_game"]')).toHaveText(String(expected.observed_game_count))

  const chart = page.getByTestId('distribution-chart')
  await expect(chart).toContainText('Observed games')
  await expect(chart).not.toContainText('Picks')
  await expect(chart).not.toContainText('Bans')

  const summaries = page.getByTestId('sample-summary')
  await expect(summaries).toHaveCount(2)
  await expect(summaries.first()).toContainText('roster observations counted')
  await expect(summaries.first()).not.toContainText('picks and')

  await page.getByTestId('filter-opponent').selectOption('syn-aurora')
  await expect(table.locator('[data-team-id="syn-basalt"]')).toHaveCount(0)
  await expect(table.locator('[data-team-id="syn-aurora"]').first()).toBeVisible()

  await page.getByTestId('evidence-button-usage-table').click()
  const drawer = page.getByTestId('evidence-drawer')
  await expect(drawer).toBeVisible()
  await expect(drawer.getByTestId('evidence-classification')).toHaveText('Verified derived calculation')
  await expect(drawer.locator('[data-field="counted-roster-observations"]')).toHaveText(/^\d+$/)
  await expect(drawer).toContainText('Historical bans and draft order are unavailable.')
  await expect(drawer).not.toContainText('Counted actions')
  await page.screenshot({ path: testInfo.outputPath('metadata-usage.png'), fullPage: true })
  await drawer.getByTestId('close-evidence').click()

  expect(new Set(hosts)).toEqual(new Set(['127.0.0.1']))
})

test('Fearless Draft Lab completes a legal Bo5 and reopens it', async ({ page }) => {
  test.setTimeout(120000)
  await page.goto('/')
  await page.getByTestId('tool-select').selectOption('fearless-draft-lab')
  await page.getByTestId('title-input').fill('E2E Fearless Bo5')
  await page.getByTestId('create-workspace').click()
  await expect(page.getByTestId('workspace-validation-status')).toHaveText('Ready')
  await page.getByTestId('draft-best-of').selectOption('5')
  await expect(page.getByTestId('draft-game-tab-game-5')).toBeVisible()

  const champion = (index: number) => `synthetic-fearless-${String(index).padStart(2, '0')}`
  const addSelection = async (team: string, action: 'pick' | 'ban', championId: string) => {
    await page.getByTestId('draft-add-team').selectOption(team)
    await page.getByTestId('draft-add-action').selectOption(action)
    await page.getByTestId('draft-add-champion').selectOption(championId)
    if (action === 'pick') await page.getByTestId('draft-add-role').selectOption('top')
    const listTestId = action === 'pick' ? `draft-picks-${team}` : `draft-bans-${team}`
    const previousCount = await page
      .getByTestId(listTestId)
      .locator('li[data-testid^="draft-selection-"]')
      .count()
    await page.getByTestId('draft-add-selection').click()
    const selectionRows = page
      .getByTestId(listTestId)
      .locator('li[data-testid^="draft-selection-"]')
    await expect.poll(() => selectionRows.count()).toBe(previousCount + 1)
  }

  for (let game = 1; game <= 5; game += 1) {
    await page.getByTestId(`draft-game-tab-game-${game}`).click()
    for (const [index, team] of ['coach-team-a', 'coach-team-b'].entries()) {
      for (let offset = 0; offset < 5; offset += 1) {
        await addSelection(team, 'ban', champion(index * 5 + offset + 1))
      }
    }
    const firstPick = 11 + (game - 1) * 10
    for (const [index, team] of ['coach-team-a', 'coach-team-b'].entries()) {
      for (let offset = 0; offset < 5; offset += 1) {
        await addSelection(team, 'pick', champion(firstPick + index * 5 + offset))
      }
    }
    await page.getByTestId('draft-mark-completed').click()
    await expect(page.getByTestId('draft-game-status')).toContainText('Completed')
  }

  await expect(page.getByTestId('draft-validity')).toHaveText('Valid coach-authored plan')
  await expect(page.getByTestId('draft-picks-coach-team-a').locator('li')).toHaveCount(5)
  await expect(page.getByTestId('draft-picks-coach-team-b').locator('li')).toHaveCount(5)
  await page.getByTestId('save-scenario').click()
  await expect(page.getByTestId('scenario-saved')).toHaveText('Scenario saved as revision 2.')
  await page.reload()
  await expect(page.getByTestId('draft-validity')).toHaveText('Valid coach-authored plan')
  await page.getByTestId('draft-game-tab-game-5').click()
  await expect(page.getByTestId('draft-game-status')).toContainText('Completed')
  await expect(page.getByTestId('draft-picks-coach-team-a').locator('li')).toHaveCount(5)
  await expect(page.getByTestId('draft-picks-coach-team-b').locator('li')).toHaveCount(5)
})

test('Braid Studio generates, revises, rejects unsupported intent, saves, and reopens', async ({ page }) => {
  const candidate = {
    schema_version: 1,
    workspace: {
      id: null,
      title: 'Studio Champion Usage',
      description: 'Synthetic generated workspace for champion usage.',
      game: 'lol',
      revision: 1,
      origin: { kind: 'ai_generated', template_id: null },
    },
    data_requirements: {
      capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
      metrics: ['lol.metadata.observed-champion-usage.v1'],
      coverage_policy: 'require_all',
    },
    layout: { columns: 12, row_height: 24, gap: 16 },
    components: [
      {
        instance_id: 'usage-chart',
        component_id: 'chart.distribution',
        component_version: 1,
        metric_id: 'lol.metadata.observed-champion-usage.v1',
        parameters: { measure: 'count', split_by: ['observed_game'] },
        position: { x: 0, y: 0, w: 8, h: 10 },
        required_capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
        evidence_policy: { required: true, allowed_classifications: ['verified_derived_calculation', 'insufficient_evidence'] },
      },
      {
        instance_id: 'usage-table',
        component_id: 'table.data',
        component_version: 1,
        metric_id: 'lol.metadata.observed-champion-usage.v1',
        parameters: { sort: 'count_desc', show_sample_status: true },
        position: { x: 8, y: 0, w: 4, h: 10 },
        required_capabilities: ['CAP-LOL-001', 'CAP-LOL-022'],
        evidence_policy: { required: true, allowed_classifications: ['verified_derived_calculation', 'insufficient_evidence'] },
      },
    ],
    shared_filters: [
      { filter_id: 'opponent', kind: 'team', label: 'Team', default: null, component_scope: ['usage-chart', 'usage-table'] },
      { filter_id: 'patch', kind: 'patch', label: 'Patch', default: null, component_scope: ['usage-chart', 'usage-table'] },
    ],
    interactions: [
      { interaction_id: 'opponent-requery', source_filter_id: 'opponent', event: 'filter.changed', targets: ['usage-chart', 'usage-table'], action: 'requery' },
      { interaction_id: 'patch-requery', source_filter_id: 'patch', event: 'filter.changed', targets: ['usage-chart', 'usage-table'], action: 'requery' },
    ],
    evidence_references: [],
    scenarios: [],
  }
  const validation = {
    status: 'ready',
    spec_digest: 'sha256:' + 'a'.repeat(64),
    schema_version: 1,
    registry_version: 'm4a-m3c.0',
    data_mode: 'synthetic',
    dataset_status: 'partial',
    dataset_version: 'synthetic-lol-draft-v1',
    issues: [],
    components: candidate.components.map((component) => ({
      instance_id: component.instance_id,
      status: 'available',
      executable: true,
    })),
  }
  const envelope = (data: unknown) => ({
    data,
    meta: { request_id: 'e2e-studio' },
  })
  await page.route(/\/api\/v1\/studio\/status(?:\?.*)?$/, (route) =>
    route.fulfill({
      json: envelope({
        enabled: true,
        provider: 'deterministic-test',
        provider_type: 'simulation',
        model: 'deterministic-test-v1',
        reason: 'simulation_test_provider',
        manifest_version: 'sha256:' + 'b'.repeat(64),
        limits: {
          max_intent_chars: 4000,
          max_output_bytes: 262144,
          timeout_seconds: 20,
          max_output_tokens: 4096,
          max_requests_per_session: 20,
          max_tokens_per_session: 50000,
        },
        usage: { request_count: 0, prompt_tokens: 0, completion_tokens: 0 },
        session_usage: null,
        privacy_notice:
          'Do not paste restricted records, credentials, or private scenario content into prompts.',
      }),
    }),
  )
  await page.route('**/api/v1/studio/manifest', (route) =>
    route.fulfill({ json: envelope({ data_mode: 'synthetic', real_grid_enabled: false, metrics: [], components: [] }) }),
  )
  await page.route('**/api/v1/studio/generate', (route) => {
    const body = route.request().postDataJSON() as { intent: string; base_spec?: typeof candidate }
    if (body.intent.toLowerCase().includes('historical ban')) {
      return route.fulfill({
        json: envelope({
          status: 'unsupported',
          candidate: null,
          validation: null,
          unsupported_reasons: [
            {
              code: 'historical_bans_unavailable',
              message: 'Historical bans and draft order are not validated for real data.',
              missing_capability: 'CAP-LOL-006',
            },
          ],
          provider: 'deterministic-test',
          model: 'deterministic-test-v1',
          game: 'lol',
          manifest_version: 'sha256:' + 'b'.repeat(64),
          usage: { prompt_tokens: 120, completion_tokens: 80, total_tokens: 200 },
          warnings: [],
          privacy_notice:
            'Do not paste restricted records, credentials, or private scenario content into prompts.',
        }),
      })
    }
    const next = JSON.parse(JSON.stringify(body.base_spec ?? candidate)) as typeof candidate
    if (body.base_spec) {
      next.workspace.title = `${next.workspace.title} — revised`
      const table = next.components.find((component) => component.component_id === 'table.data')
      if (table) table.parameters = { ...table.parameters, sort: 'count_asc' }
    }
    return route.fulfill({
      json: envelope({
        status: 'candidate',
        candidate: next,
        validation,
        unsupported_reasons: [],
        provider: 'deterministic-test',
        model: 'deterministic-test-v1',
        game: 'lol',
        manifest_version: 'sha256:' + 'b'.repeat(64),
        usage: { prompt_tokens: 120, completion_tokens: 80, total_tokens: 200 },
        warnings: [],
        privacy_notice:
          'Do not paste restricted records, credentials, or private scenario content into prompts.',
      }),
    })
  })

  await page.goto('/studio')
  await expect(page.getByTestId('studio-status')).toContainText('deterministic-test')
  await page.getByTestId('studio-request').fill('Create a champion usage workspace with chart, table and filters')
  await page.getByTestId('studio-generate').click()
  await expect(page.getByTestId('studio-validation')).toContainText('Candidate: ready')
  await expect(page.getByTestId('workspace-canvas')).toBeVisible()

  await page.getByTestId('studio-request').fill('Revise the table to ascending order')
  await page.getByTestId('studio-generate').click()
  await expect(page.getByTestId('studio-spec-editor')).toHaveValue(/count_asc/)

  await page.getByTestId('studio-request').fill('Show historical bans and draft order')
  await page.getByTestId('studio-generate').click()
  await expect(page.getByTestId('studio-unsupported')).toContainText('historical_bans_unavailable')

  await page.getByTestId('studio-request').fill('Create a champion usage workspace with chart, table and filters')
  await page.getByTestId('studio-generate').click()
  await expect(page.getByTestId('studio-validation')).toContainText('Candidate: ready')
  await page.getByTestId('studio-save').click()
  await expect(page).toHaveURL(/\/workspaces\/[a-f0-9]{32}$/)
  await expect(page.getByTestId('workspace-validation-status')).toHaveText('Ready')
  await expect(page.getByTestId('workspace-canvas')).toBeVisible()
  await expect(page.getByTestId('runtime-status')).toContainText('Runtime AI disabled')
})

test('Fearless Draft Lab branches, compares, saves, and reopens alternatives', async ({ page }) => {
  await page.goto('/')
  await page.getByTestId('tool-select').selectOption('fearless-draft-lab')
  await page.getByTestId('title-input').fill('E2E Branch Comparison')
  await page.getByTestId('create-workspace').click()
  await expect(page.getByTestId('workspace-validation-status')).toHaveText('Ready')

  const addPick = async (teamId: string, championId: string) => {
    await page.getByTestId('draft-add-team').selectOption(teamId)
    await page.getByTestId('draft-add-action').selectOption('pick')
    await page.getByTestId('draft-add-champion').selectOption(championId)
    await page.getByTestId('draft-add-role').selectOption('top')
    await page.getByTestId('draft-add-selection').click()
  }

  await addPick('coach-team-a', 'synthetic-fearless-01')
  await page.getByTestId('scenario-duplicate').click()
  await expect(page.getByTestId('scenario-select')).toHaveValue('scenario-2')
  await expect(page.getByTestId('scenario-name')).toHaveValue('Baseline alternative')
  await page.getByTestId('scenario-name').fill('Aggressive alternative')
  await page.getByTestId('scenario-name').press('Tab')

  const copied = page
    .getByTestId('draft-picks-coach-team-a')
    .locator('button[data-testid^="remove-selection-"]')
  await copied.first().click()
  await addPick('coach-team-a', 'synthetic-fearless-02')

  await page.getByTestId('scenario-compare').click()
  await expect(page.getByTestId('comparison-game-2')).toContainText('Aster')
  await expect(page.getByTestId('comparison-game-2')).toContainText('Bastion')
  await expect(page.getByTestId('comparison-evidence')).toBeVisible()

  await page.getByTestId('save-scenario').click()
  await expect(page.getByTestId('scenario-saved')).toHaveText('Scenario saved as revision 2.')
  await page.reload()
  await expect(page.getByTestId('scenario-select')).toHaveValue('baseline')
  await page.getByTestId('scenario-select').selectOption('scenario-2')
  await expect(page.getByTestId('scenario-name')).toHaveValue('Aggressive alternative')
  await expect(page.getByTestId('draft-picks-coach-team-a')).toContainText('Bastion')
  await page.getByTestId('scenario-compare').click()
  await expect(page.getByTestId('comparison-game-2')).toContainText('Aster')
  await expect(page.getByTestId('comparison-game-2')).toContainText('Bastion')
})

test('match preparation saves evidence, a coach brief, and a read-only presentation', async ({ page }) => {
  test.setTimeout(120000)
  const hosts = trackRequests(page)
  await page.goto('/')
  await expect(page.getByTestId('runtime-ai-status')).toHaveText('Runtime AI: disabled')

  // Two existing workspaces are attached to the preparation; nothing is generated by AI.
  await page.getByTestId('tool-select').selectOption('lol-metadata-usage-explorer')
  await page.getByTestId('title-input').fill('E2E Prep Metadata Usage')
  await page.getByTestId('create-workspace').click()
  await expect(page).toHaveURL(/\/workspaces\/[a-f0-9]{32}$/)
  const usageWorkspaceId = page.url().split('/').pop()!

  await page.goto('/')
  await page.getByTestId('tool-select').selectOption('fearless-draft-lab')
  await page.getByTestId('title-input').fill('E2E Prep Fearless')
  await page.getByTestId('create-workspace').click()
  await expect(page).toHaveURL(/\/workspaces\/[a-f0-9]{32}$/)
  const fearlessWorkspaceId = page.url().split('/').pop()!

  await page.getByRole('link', { name: 'Prepare' }).click()
  await expect(page).toHaveURL(/\/prepare$/)
  await page.getByTestId('preparation-our-team').fill('E2E Our Team')
  await page.getByTestId('preparation-opponent').fill('E2E Opponent')
  await page.getByTestId('preparation-date').fill('2026-12-20')
  await page.getByTestId('preparation-best-of').selectOption('3')
  await page.getByTestId('preparation-title').fill('E2E Match Preparation')
  await page.getByTestId('preparation-notes').fill('Synthetic coach context.')
  await page.getByTestId('preparation-objectives').fill('Review observed usage\nConfirm draft plan')
  await expect(page.getByTestId('preparation-historical-period')).toHaveValue('Unavailable')
  await expect(page.getByTestId('preparation-tournament-context')).toHaveValue('Unavailable')
  await page.getByTestId('create-preparation').click()
  await expect(page).toHaveURL(/\/prepare\/[a-f0-9]{32}$/)
  const preparationId = page.url().split('/').pop()!
  await expect(page.getByTestId('session-revision')).toHaveText('Revision 1')

  await page.getByTestId('link-workspace-select').selectOption(usageWorkspaceId)
  await page.getByTestId('link-role-select').selectOption('scouting')
  await page.getByTestId('link-workspace').click()
  await expect(page.getByTestId('link-message')).toHaveText('Workspace linked at revision 2.')
  await page.getByTestId('link-workspace-select').selectOption(fearlessWorkspaceId)
  await page.getByTestId('link-role-select').selectOption('draft')
  await page.getByTestId('link-workspace').click()
  await expect(page.getByTestId('link-message')).toHaveText('Workspace linked at revision 3.')
  await expect(page.getByTestId('linked-workspaces')).toContainText('E2E Prep Metadata Usage')
  await expect(page.getByTestId('linked-workspaces')).toContainText('E2E Prep Fearless')

  // Compare two coach-authored Fearless branches before saving the evidence-backed finding.
  await page.getByTestId('linked-workspaces').getByRole('link', { name: 'E2E Prep Fearless' }).click()
  await expect(page).toHaveURL(new RegExp(`/workspaces/${fearlessWorkspaceId}\\?preparation=${preparationId}`))
  await page.getByTestId('draft-add-team').selectOption('coach-team-a')
  await page.getByTestId('draft-add-action').selectOption('pick')
  await page.getByTestId('draft-add-champion').selectOption('synthetic-fearless-01')
  await page.getByTestId('draft-add-role').selectOption('top')
  await page.getByTestId('draft-add-selection').click()
  await expect(page.getByTestId('draft-picks-coach-team-a')).toContainText('Aster (synthetic)')
  await page.getByTestId('scenario-duplicate').click()
  await expect(page.getByTestId('scenario-select')).toHaveValue('scenario-2')
  const copied = page
    .getByTestId('draft-picks-coach-team-a')
    .locator('button[data-testid^="remove-selection-"]')
  await copied.first().click()
  await page.getByTestId('draft-add-champion').selectOption('synthetic-fearless-02')
  await page.getByTestId('draft-add-selection').click()
  await expect(page.getByTestId('draft-picks-coach-team-a')).toContainText('Bastion (synthetic)')
  await page.getByTestId('scenario-compare').click()
  await expect(page.getByTestId('comparison-game-2')).toContainText('Aster')
  await expect(page.getByTestId('comparison-game-2')).toContainText('Bastion')

  await page.goto(`/prepare/${preparationId}`)
  await page.getByTestId('linked-workspaces').getByRole('link', { name: 'E2E Prep Metadata Usage' }).click()
  await expect(page).toHaveURL(new RegExp(`/workspaces/${usageWorkspaceId}\\?preparation=${preparationId}`))
  await expect(page.getByTestId('sample-summary').first()).toBeVisible()
  await page.getByTestId('save-finding-usage-table').click()
  const dialog = page.getByTestId('save-finding-dialog')
  await expect(dialog).toBeVisible()
  await expect(dialog.getByTestId('save-finding-session')).toHaveValue(preparationId)
  await dialog.getByTestId('save-finding-note').fill('Usage finding for the coach brief.')
  await dialog.getByTestId('save-finding-submit').click()
  await expect(dialog.getByTestId('save-finding-success')).toContainText('E2E Match Preparation')
  await dialog.getByTestId('save-finding-session-link').click()
  await expect(page).toHaveURL(`/prepare/${preparationId}`)
  await expect(page.getByTestId('saved-findings')).toContainText('Metadata-observed champion usage')
  await expect(page.locator('textarea[data-testid^="finding-note-"]')).toHaveValue(
    'Usage finding for the coach brief.',
  )

  await page.getByTestId('open-brief').click()
  await expect(page).toHaveURL(`/prepare/${preparationId}/brief`)
  await page.getByTestId('brief-summary').fill('Staff review summary.')
  await page.getByTestId('observation-input').fill('Protect the early jungle path.')
  await page.getByTestId('add-observation').click()
  await page.getByTestId('checklist-input').fill('Confirm the fearless branch')
  await page.getByTestId('add-checklist').click()
  await page.getByTestId('brief-save').click()
  await expect(page.getByTestId('brief-saved')).toHaveText(/Coach Brief saved as revision \d+\./)

  await page.getByTestId('open-presentation').click()
  await expect(page).toHaveURL(`/prepare/${preparationId}/brief/present`)
  const presentation = page.getByTestId('brief-presentation')
  await expect(presentation).toContainText('Staff review summary.')
  await expect(presentation).toContainText('Protect the early jungle path.')
  await expect(presentation).toContainText('Confirm the fearless branch')
  await expect(presentation).toContainText('Usage finding for the coach brief.')
  await expect(page.getByTestId('brief-save')).toHaveCount(0)
  await expect(page.getByTestId('print-brief')).toBeVisible()
  await expect(page.getByTestId('runtime-status')).toContainText('Runtime AI disabled')

  expect(new Set(hosts)).toEqual(new Set(['127.0.0.1']))
})
