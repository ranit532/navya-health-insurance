// Copies the generated architecture diagrams into public/diagrams (git-ignored copy).
import { cpSync, existsSync, mkdirSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const src = join(import.meta.dirname, '..', '..', 'docs', 'diagrams')
const dst = join(import.meta.dirname, '..', 'public', 'diagrams')
mkdirSync(dst, { recursive: true })
if (existsSync(src)) {
  for (const f of readdirSync(src)) if (/\.(png|svg)$/.test(f)) cpSync(join(src, f), join(dst, f))
}
