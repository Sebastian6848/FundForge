import assert from 'node:assert/strict'
import test from 'node:test'
import { buildParams, defaultForm, strategyCards } from '../../src/features/backtesting/strategies.js'

test('每个可执行策略的默认参数都有明确映射', () => {
  const form = defaultForm('2025-01-01', '2026-01-01')
  for (const { key } of strategyCards) {
    if (key === 'download') continue
    assert.ok(Object.values(buildParams(key, form)).every(v => v !== undefined), key)
  }
  assert.equal(buildParams('ma_timing', { ...form, maDays: 7 }).ma_days, 7)
  assert.equal(buildParams('double_down', { ...form, doubleMinIntervalDays: 1 }).min_trade_interval_days, 6)
  assert.throws(() => buildParams('unknown', form))
})
