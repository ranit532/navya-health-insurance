import { test } from '@playwright/test'

// Not a test of behaviour: captures screenshots for human review. Run with SCREENSHOTS=1.
test.skip(!process.env.SCREENSHOTS, 'set SCREENSHOTS=1 to capture')

test('capture screens', async ({ page }) => {
  const dir = process.env.SCREENSHOTS_DIR ?? 'test-results/screens'
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.goto('/')
  await page.getByTestId('login-admin').click()
  await page.getByRole('heading', { name: /Welcome/ }).waitFor()
  const go = (label: string) => page.getByRole('navigation').first().getByRole('link', { name: label }).click()
  await go('Test lab')
  await page.getByRole('button', { name: 'Run all' }).click()
  await page.waitForTimeout(5000)
  await page.screenshot({ path: `${dir}/testlab.png`, fullPage: true })
  await go('Claims assistant')
  await page.getByTestId('mode-LIVE').click()
  await page.getByTestId('submit').click()
  await page.getByTestId('answer-text').waitFor()
  await page.screenshot({ path: `${dir}/copilot.png`, fullPage: true })
  await page.getByTestId('open-trace').click()
  await page.waitForTimeout(3000)
  await page.getByTestId('stage-3').click()
  await page.screenshot({ path: `${dir}/trace.png`, fullPage: true })
  for (const [label, name] of [['Overview', 'overview'], ['Data explorer', 'data'], ['Adjuster queue', 'review'], ['Evaluations', 'evals'], ['Architecture', 'architecture']]) {
    await go(label)
    await page.waitForTimeout(1200)
    await page.screenshot({ path: `${dir}/${name}.png`, fullPage: true })
  }
})
