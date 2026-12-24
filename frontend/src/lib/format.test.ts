import { describe, expect, it } from 'vitest'
import { ago, inr, isTerminal, ms, pct, title, usd } from './format'

describe('format', () => {
  it('formats money and time', () => {
    expect(usd(0)).toBe('$0')
    expect(usd(0.0094)).toBe('$0.00940')
    expect(usd(1.234)).toBe('$1.23')
    expect(ms(0.5)).toBe('500 µs')
    expect(ms(12.34)).toBe('12.3 ms')
    expect(ms(2500)).toBe('2.50 s')
  })
  it('uses Indian digit grouping for rupees', () => {
    expect(inr(129520)).toBe('₹1,29,520')
  })
  it('formats percentages, titles and ages', () => {
    expect(pct(0.864, 1)).toBe('86.4%')
    expect(title('missing_discharge_summary')).toBe('Missing discharge summary')
    expect(ago(100, 130)).toBe('30s ago')
    expect(ago(0, 7200)).toBe('2h ago')
  })
  it('knows terminal run states', () => {
    expect(isTerminal('needs_human')).toBe(true)
    expect(isTerminal('running')).toBe(false)
  })
})
