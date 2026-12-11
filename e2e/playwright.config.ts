import { defineConfig, devices } from '@playwright/test'

// Synthetic-mode journeys against the real backend and the production frontend build.
// Both servers bind to loopback; the backend uses a throwaway database under the ignored .local/ dir.
const apiPort = Number(process.env.E2E_API_PORT ?? 8010)
const webPort = Number(process.env.E2E_WEB_PORT ?? 4180)
const runId = `${Date.now()}-${process.pid}`
const appDb = process.env.E2E_APP_DB ?? `${process.cwd()}/../.local/e2e/app-${runId}.sqlite`

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  outputDir: process.env.E2E_OUTPUT_DIR ?? `${process.cwd()}/../.local/e2e/test-results-${runId}`,
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } }],
  webServer: [
    {
      command: 'cd ../backend && uv run --frozen matchbraid-api',
      url: `http://127.0.0.1:${apiPort}/api/v1/ready`,
      env: {
        MATCHBRAID_APP_DB: appDb,
        MATCHBRAID_API_PORT: String(apiPort),
        MATCHBRAID_DATA_MODE: 'synthetic',
        MATCHBRAID_AI_PROVIDER: 'disabled',
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: 'cd ../frontend && pnpm build && pnpm preview',
      url: `http://127.0.0.1:${webPort}`,
      env: { MATCHBRAID_API_URL: `http://127.0.0.1:${apiPort}`, MATCHBRAID_WEB_PORT: String(webPort) },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
})
