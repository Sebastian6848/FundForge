import assert from 'node:assert/strict'
import { applyFundQuote, getCurrentPrice, getFundNavByDate } from '../../src/features/portfolio/components/realtime/quotes.js'
import test from 'node:test'
import { formatPrice, formatStamp, formatUnits, calculatePosition, fundPositions, holdingReturn, restoreHoldings } from '../../src/features/portfolio/positions.js'

test('014855 估算涨幅按公布净值计算，持仓收益率按固定成本计算', () => {
  const code = '014855'
  const fund = { code, dwjz: 0.8912 }
  const { share, cost } = restoreHoldings({
    funds: [fund], holdings: { [code]: { share: 10000, cost: fund.dwjz, profit: -1088 } }
  })[code]
  const principal = share * cost
  assert.equal(principal, 10000)
  const value = share * fund.dwjz
  assert.equal(holdingReturn(value - principal, principal).toFixed(2), '-10.88')
  assert.equal(holdingReturn(value * 1.0043 - principal, principal).toFixed(2), '-10.50')
  assert.equal(holdingReturn(100, 0), null)
})

test('更新、清仓和新增基金保留同码股票和现金', () => {
  const stock = { kind: 'stock', code: '000001', units: 10, cost: 8 }
  const cash = { kind: 'cash', units: 100 }
  const fund = { kind: 'fund', name: '基金', code: stock.code, units: 100, cost: 1 }
  const book = { positions: [stock, fund, cash] }
  const updated = fundPositions(book, { [stock.code]: { share: 50, cost: 1 } }, [])
  assert.deepEqual(updated, [stock, { ...fund, units: 50 }, cash])
  assert.deepEqual(fundPositions(book, {}, []), [stock, cash])
  assert.deepEqual(fundPositions({ positions: [] }, { [stock.code]: { share: 100, cost: 1 } }, [fund]), [fund])
})

test('按最新公布净值折算份额，忽略当日估算', () => {
  const fund = applyFundQuote({ code: '014855', netWorthTrend: [{date: '2026-01-04', net_worth: 0.88}] }, {
    net_worth: 0.8912, net_worth_date: '2026-01-05', estimated: true, price: 0.895,
    stamp: '2026-01-06 14:00', change_pct: 0.43
  })
  assert.equal(getCurrentPrice(fund), 0.895)
  assert.equal(fund.gszzl, 0.43)
  const price = getFundNavByDate(fund, '2026-01-05')
  assert.equal(getFundNavByDate(fund, '2026-01-04'), 0.88)
  const published = applyFundQuote(fund, {
    net_worth: 0.892, net_worth_date: '2026-01-06', estimated: false, price: 0.892, change_pct: 0
  })
  assert.equal(getCurrentPrice(published), 0.892)
  assert.equal(published.gszzl, 0)
  assert.equal(published.gsz, null)
  assert.equal(applyFundQuote(published, null).gszzl, null)
  assert.deepEqual(calculatePosition(8912, -1088, price), { units: 10000, cost: 1 })
  assert.deepEqual(calculatePosition(1025, 25, 10.25), { units: 100, cost: 10 })
})

test('按分回显的金额和收益原样保存时保留成本和数量精度', () => {
  const original = { units: 10.321, cost: 1.0001 }
  assert.deepEqual(calculatePosition(10.32, 0, 1, original), original)
  assert.equal(calculatePosition(10.32, -2, 1, original).units, 10.321)
  for (const args of [[1, 2, 1], [0, 0, 1], [1, 0, 0], [1, '', 1], [1, 0, NaN]])
    assert.equal(calculatePosition(...args), null)
})

test('持有份额、成本价和净值四舍五入并保留末尾零', () => {
  assert.equal(formatUnits(1.005), '1.01')
  assert.equal(formatUnits(10), '10.00')
  assert.equal(formatPrice('1.23455'), '1.2346')
  assert.equal(formatPrice(2.1), '2.1000')
  assert.equal(formatPrice(null), '—')
  assert.equal(formatStamp('2026-01-05T14:35:00'), '2026-01-05 14:35')
})
