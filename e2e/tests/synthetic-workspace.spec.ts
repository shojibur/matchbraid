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
  // One synthetic metric is implemented, so League of Legends is partial, never fully ready.
  await expect(page.getByTestId('data-quality')).toContainText('Partial coverage')
  await expect(page.getByTestId('data-quality')).toContainText('4 of 28 registered capabilities available')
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
