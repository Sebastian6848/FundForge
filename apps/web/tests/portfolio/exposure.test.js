import assert from 'node:assert/strict'
import test from 'node:test'
import { flowLayout, stockRows } from '../../src/features/portfolio/components/exposure/exposure.js'

const fund = { kind: 'fund', code: '000001', name: '示例基金' }
const direct = { kind: 'stock', code: '000001', value: 500 }
const exposure = [
  { code: '000001', value: 600, parts: [direct, { ...fund, value: 100 }] },
  { code: '600000', value: 200, parts: [{ ...fund, value: 200 }] }
]

test('按股票汇合直持和基金连线，线宽随金额增大', () => {
  const rows = stockRows(exposure)
  const { left, edges, right } = flowLayout(rows, 500)
  assert.deepEqual(left.map(row => row.value), [500, 300])
  assert.deepEqual(right.map(row => row.value), [600, 200])
  assert.equal(edges.length, 3)
  assert.ok(edges[0].width > edges[2].width && edges[2].width > edges[1].width)
  assert.equal(edges[0].stock.color, edges[1].stock.color)
  assert.notEqual(edges[0].stock.color, edges[2].stock.color)
})

test('筛选单只基金重排金额并保持配色，区分同码直持股票', () => {
  const rows = stockRows(exposure, fund.code)
  assert.deepEqual(rows.map(row => row.value), [200, 100])
  assert.equal(rows[1].color, stockRows(exposure)[0].color)
  assert.deepEqual(stockRows(exposure, 'direct').map(row => row.value), [500])
})

test('按全账本不同基金代码判断重合，排除直接持股和重复记录', () => {
  const same = exposure[0]
  const another = { ...fund, code: '000002', value: 30 }
  const shared = { ...same, parts: [...same.parts, another], value: 630 }
  assert.equal(stockRows([same])[0].fundCount, 1)
  assert.equal(stockRows([{ ...same, parts: [...same.parts, same.parts[1]] }])[0].fundCount, 1)
  const [filtered] = stockRows([shared], fund.code)
  assert.equal(filtered.fundCount, 2)
  assert.equal(filtered.value, 100)
  assert.equal(stockRows([shared])[0].value, 630)
})

test('完整穿透图保留所有股票及连线', () => {
  const stocks = Array.from({ length: 120 }, (_, i) => ({ ...exposure[1], code: String(600000 + i) }))
  const graph = flowLayout(stockRows(stocks), 200)
  assert.equal(graph.right.length, 120)
  assert.equal(graph.left[0].links.length, 120)
  assert.equal(graph.left[0].value, 24000)
})
