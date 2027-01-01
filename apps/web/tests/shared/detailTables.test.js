import assert from 'node:assert/strict'
import test from 'node:test'
import { fitColumns, maxima, sortRows } from '../../src/shared/tables/rows.js'
import { historyTable, positionHistory, scaleHistory } from '../../src/features/funds/components/holdings/history.js'
import { annualChange } from '../../src/features/stocks/ratios.js'

test('明细保留全部记录，按数值排序，零值保留且缺失排末', () => {
  const rows = [null, 0, 2, 10, 50].map((n, i) => ({ name: 'ETF ' + i, n, delta: i === 4 ? -1 : 1 }))
  const sorted = (desc) => sortRows(rows, 'n', desc)
  assert.deepEqual(
    sorted(true).map((r) => r.n),
    [50, 10, 2, 0, null],
  )
  assert.deepEqual(
    sorted(false).map((r) => r.n),
    [0, 2, 10, 50, null],
  )
  assert.equal(maxima(sorted(true), 'n').get(''), 50)
  assert.equal(rows[0].n, null)
})

test('持有人占比变化按相邻披露期计算，缺报不跨期相减', () => {
  const table = historyTable(
    ['2024-06', '2024-12', '2025-06', '2025-12'],
    [
      { name: '个人持有比例', data: [99, 100, null, 90] },
      { name: '机构持有比例', data: [1, 0, null, 10] },
    ],
    true,
  )
  assert.equal(table.primary, '机构持有比例')
  assert.deepEqual(
    table.rows.map((row) => row.delta),
    [null, -1, null, null],
  )
})

test('财报同比按同币种同月日匹配，基数非正或缺失时留空，横条按币种隔离', () => {
  const rows = [
    ['2025-12-31', 'CNY', 12],
    ['2025-09-30', 'CNY', 2],
    ['2024-12-31', 'CNY', 10],
    ['2024-09-30', 'CNY', 0],
    ['2023-12-31', 'USD', -50],
  ].map(([period_end, currency, n]) => ({ period_end, currency, n, income: { revenue: n } }))
  assert.deepEqual(annualChange(rows, 'income', 'revenue'), [20, null, null, null, null])
  assert.deepEqual(
    [...maxima(rows, 'n', 'currency')],
    [
      ['CNY', 12],
      ['USD', 50],
    ],
  )
})

test('仓位估算按日期去重并计算百分点，保留零仓位', () => {
  const rows = positionHistory([
    { date: '2026-03-03', position_percentage: 72.5 },
    { date: '2026-03-01', position_percentage: 0 },
    { date: '2026-03-02', position_percentage: null },
    { date: '2026-03-03', position_percentage: 71.8 },
  ])
  assert.deepEqual(rows, [
    { date: '2026-03-01', value: 0, delta: null },
    { date: '2026-03-03', value: 71.8, delta: 71.8 },
  ])
  assert.deepEqual(positionHistory(null), [])
})

test('规模增减只比较相邻披露，不跨越缺失值', () => {
  const rows = scaleHistory({
    categories: ['A', 'B', 'C', 'D', 'E'],
    series: [{ y: 1.2 }, { y: 1.1, mom: '-8.33%' }, { y: null }, { y: 0 }, { y: 2 }],
  })
  assert.deepEqual(rows.map(row => row.delta), [null, -0.1, null, null, 2])
  assert.equal(rows[1].mom, -8.33)
})

test('窄表保留标识和核心指标，跳过放不下的长列并利用余宽', () => {
  const keys = ['date', 'description', 'close', 'change', 'amount']
  const widths = [90, 230, 65, 75, 85]
  const priority = ['missing', 'close', 'change']
  assert.deepEqual([...fitColumns(keys, widths, 240, priority)], [0, 2, 3])
  assert.deepEqual([...fitColumns(keys, widths, 100, priority)], [0, 2])
  assert.equal(fitColumns(keys, widths, 545, priority).size, keys.length)
})
