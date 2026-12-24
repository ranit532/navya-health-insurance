import { expect, test, type Page } from '@playwright/test'

// Fail any test that triggers a Content-Security-Policy violation or an uncaught page error.
test.beforeEach(async ({ page }) => {
  const problems: string[] = []
  page.on('console', (m) => { if (m.type() === 'error' && /Content Security Policy|Refused to/i.test(m.text())) problems.push(m.text()) })
  page.on('pageerror', (e) => problems.push(e.message))
  ;(page as Page & { problems?: string[] }).problems = problems
})
test.afterEach(async ({ page }) => {
  expect((page as Page & { problems?: string[] }).problems ?? []).toEqual([])
})

// The token lives in memory only, so a full page load signs out: navigate with in-app links.
async function go(page: Page, label: string) {
  await page.getByRole('navigation').first().getByRole('link', { name: label }).click()
}

async function login(page: Page, userId: string) {
  await page.goto('/')
  await page.getByTestId(`login-${userId}`).click()
  await expect(page.getByTestId('whoami').or(page.getByRole('button', { name: 'Open menu' }))).toBeVisible()
}

test('login shows demo users and signs in as adjuster @mobile', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Sign in as a demo user')).toBeVisible()
  await page.getByTestId('login-adjuster-t-retail').click()
  await expect(page.getByRole('heading', { name: /Welcome/ })).toBeVisible()
  await expect(page.getByTestId('mode-badge').first()).toHaveText('MOCK')
})

test('token is not stored in web storage', async ({ page }) => {
  await login(page, 'admin')
  const stored = await page.evaluate(() => JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage }))
  expect(stored).not.toMatch(/eyJ/)
})

test('dry run shows the exact prompt and stops before the LLM', async ({ page }) => {
  await login(page, 'admin')
  await go(page, 'Claims assistant')
  await page.getByTestId('mode-DRY_RUN').click()
  await page.getByTestId('submit').click()
  await expect(page.getByTestId('dry-run-result')).toBeVisible()
  await expect(page.getByText('DRY_RUN stopped before the LLM')).toBeVisible()
  await expect(page.getByTestId('copilot-run').getByTestId('mode-badge')).toHaveText('DRY_RUN')
})

test('trace view lights up stages and opens stage details', async ({ page }) => {
  await login(page, 'admin')
  await go(page, 'Claims assistant')
  await page.getByTestId('mode-LIVE').click()
  await page.getByTestId('submit').click()
  await expect(page.getByTestId('answer-text')).toContainText('[MOCK]')
  await page.getByTestId('open-trace').click()
  await expect(page.getByTestId('trace-view')).toBeVisible()
  await expect(page.getByTestId('stage-5')).toHaveAttribute('data-state', 'ok')
  await page.getByTestId('stage-3').click()
  await expect(page.getByTestId('stage-detail')).toContainText('Retrieved chunks')
  await page.getByTestId('stage-2').click()
  await expect(page.getByTestId('stage-detail')).toContainText('Semantic cache')
})

test('test lab prompt-injection scenario passes', async ({ page }) => {
  await login(page, 'admin')
  await go(page, 'Test lab')
  await page.getByTestId('run-prompt_injection').click()
  await expect(page.getByTestId('scenario-prompt_injection').getByTestId('pass')).toBeVisible({ timeout: 15_000 })
})

test('claimant cannot see staff screens', async ({ page }) => {
  await login(page, 'claimant-c0245')
  await expect(page.getByRole('link', { name: 'Test lab' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Adjuster queue' })).toHaveCount(0)
  // Roles are enforced in the API too, not only in the UI.
  const token = await page.evaluate(async () => {
    const r = await fetch('http://localhost:8000/api/auth/dev-login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ user_id: 'claimant-c0245' }) })
    return ((await r.json()) as { access_token: string }).access_token
  })
  const res = await page.request.get('http://localhost:8000/api/review/queue', { headers: { Authorization: `Bearer ${token}` } })
  expect(res.status()).toBe(403)
})

test('stopped state when the API is unreachable @mobile', async ({ page }) => {
  await page.route('**/health', (r) => r.abort())
  await page.goto('/')
  await expect(page.getByTestId('stopped-banner')).toContainText('System is stopped, run scripts/start.sh')
  await expect(page.getByTestId('pipeline-diagram')).toBeVisible()
  await page.getByRole('tab', { name: 'Architecture' }).click()
  await expect(page.getByRole('img', { name: 'AWS deployment' })).toBeVisible()
})
