import assert from 'node:assert/strict'
import test from 'node:test'
import { remainingShares, settleQueue } from '../../src/features/portfolio/components/realtime/settlement.js'

test('清仓容忍浮点误差，保留真实余量并拒绝超卖', () => {
  assert.equal(remainingShares(0.1 + 0.2, 0.3), 0)
  assert.equal(remainingShares(0.3, 0.1 + 0.2), 0)
  assert.ok(remainingShares(1, 0.999999) > 0)
  assert.ok(remainingShares(1, 1.000001) < 0)
})

test('异步结算保留新挂单，跳过已取消的挂单，失败的交易可重试', async () => {
  const pending = { value: [{ id: 1 }, { id: 2 }, { id: 3 }] }
  const settling = { value: null }
  const seen = []
  const saved = []
  let resolve
  const work = settleQueue(pending, settling, txn => {
    seen.push(txn.id)
    return txn.id === 1 ? new Promise(done => { resolve = done }) : false
  }, () => saved.push(pending.value.map(t => t.id)))
  assert.equal(settling.value, 1)
  pending.value = pending.value.filter(txn => txn.id !== 2)
  pending.value.push({ id: 4 })
  resolve(true)
  await work
  assert.deepEqual(seen, [1, 3])
  assert.deepEqual(saved, [[3, 4]])
  assert.equal(settling.value, null)
})
