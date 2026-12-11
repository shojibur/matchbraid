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
  await expect(page.getByTestId('data-quality')).toContainText('No dataset configured')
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
  await expect(page.getByTestId('workspace-validation-status')).toHaveText('Valid · capabilities unavailable')
  const slots = page.locator('[data-instance-id]')
  await expect(slots).toHaveCount(2)
  await expect(slots.first()).toHaveAttribute('data-state', 'unavailable')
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
