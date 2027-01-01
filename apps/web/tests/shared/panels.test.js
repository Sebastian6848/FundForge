import assert from 'node:assert/strict'
import test from 'node:test'
import { monthlyChanges } from '../../src/shared/performance/months.js'
import { ratios } from '../../src/features/stocks/ratios.js'
import { sortRows } from '../../src/shared/tables/rows.js'

test('月度涨跌跨年取上月末，保留零涨跌，不跨缺失月', () => {
  const result = monthlyChanges([
    ['20250131', 125], ['2024-12-30', 80], ['20241231', 100],
    ['20250102', 110], ['20250228', 125], ['20250301', null], ['20250430', 160]
  ].map(([date, value]) => ({date, value})))
  const months = [...result.values()]
  assert.deepEqual(months.map(m => m.change), [25, 0])
  assert.deepEqual(months[0].days.map(d => d.value), [100, 110, 125])
})

test('毛利率优先使用披露毛利润，缺失时按成本补算，保留亏损和零值', () => {
  const rows = [
    { revenue: 100, gross_profit: 50, cost_of_revenue: 40, net_income: -10 },
    { revenue: 100, cost_of_revenue: 75, net_income: 0 },
    { revenue: 0, gross_profit: 10 }, {}
  ].map(income => ({income}))
  assert.deepEqual(ratios(rows, 'income'), [
    {name: '毛利率', data: [50,25,null,null]},
    {name: '净利率', data: [-10,0,null,null]}
  ])
})

test('经营现金流为负时留空，资本支出按绝对值展示', () => {
  const rows = [100,-100].map(operating_cash_flow => ({
    cash_flow: {capital_expenditure: -25, operating_cash_flow}
  }))
  assert.deepEqual(ratios(rows, 'cash_flow')[0].data, [25,null])
})

test('增减持按持股数排序，零持股可排序，缺失值始终置底', () => {
  const rows = [null, 0, 123].map(holding => ({
    date:'2026-02-01', extra:'减持', start:'2025-11-15', value:42, holding
  }))
  const select = desc => sortRows(rows, 'holding', desc)
  assert.deepEqual(select(true).map(r=>r.holding), [123,0,null])
  assert.deepEqual(select(false).map(r=>r.holding), [0,123,null])
})

test('解禁按日期倒序，保留同日多批次及原始顺序', () => {
  const rows = ['01','02','02'].map((day, id) => ({date:'2026-06-'+day, id}))
  assert.deepEqual(sortRows(rows, 'date', true).map(r => r.id), [1, 2, 0])
})
