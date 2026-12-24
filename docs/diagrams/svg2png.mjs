// Rasterise docs/diagrams/00-architecture.svg to PNG at 2x using the Playwright
// Chromium installed for the frontend tests. Run from the repo root:
//   node docs/diagrams/svg2png.mjs
import { createRequire } from 'node:module'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

const here = import.meta.dirname
const require = createRequire(join(here, '..', '..', 'frontend', 'package.json'))
const { chromium } = require('@playwright/test')

const svg = readFileSync(join(here, '00-architecture.svg'), 'utf8')
const [, w, h] = svg.match(/width="(\d+)" height="(\d+)"/)
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 2 })
await page.setContent(`<html><body style="margin:0">${svg}</body></html>`)
await page.locator('svg').screenshot({ path: join(here, '00-architecture.png') })
await browser.close()
console.log('wrote 00-architecture.png')
