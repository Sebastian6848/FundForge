import test from 'node:test'
import assert from 'node:assert/strict'
import { legacyEntries, migrateJournal } from '../../src/features/portfolio/components/account/migration.js'

const book = { id: 3, revision: 1 }
const txn = { id: 'a', fundCode: '000001', tradeDate: '2025-02-03', type: 'buy', inputValue: 100 }
const key = 'ledger:3:realtime_pending_txns'
function fixture() {
  const rows = new Map([[key, JSON.stringify([txn])], ['realtime_pending_txns', 'other']])
  return { getItem: k => rows.get(k) ?? null, setItem: (k,v) => rows.set(k,v), removeItem: k => rows.delete(k) }
}
test('兼容挂单队列，检查同一编号的记录', () => {
  const [entry] = legacyEntries([], [txn])
  assert.equal(entry.amount, 100)
  assert.equal(entry.status, 'pending')
  assert.equal(legacyEntries([entry], [txn]).length, 1)
  assert.throws(() => legacyEntries([entry], [{ ...txn, inputValue: 120 }]))
})
test('只清理服务端已确认且内容未变化的账本键', async () => {
  const storage = fixture()
  await assert.rejects(migrateJournal(storage, book, async () => { throw Error() }))
  await assert.rejects(migrateJournal(storage, book, async () => ({ data: { book, transactions: [] } })))
  assert.ok(storage.getItem(key))
  await assert.rejects(migrateJournal(storage, book, async () => {
    storage.setItem(key, '[]')
    return { data: { book, transactions: [txn] } }
  }))
  assert.equal(storage.getItem(key), '[]')
  storage.setItem(key, JSON.stringify([txn]))
  const saved = await migrateJournal(storage, book, async (id, body) => {
    assert.equal(id, 3)
    assert.equal(body.action, 'migrate')
    assert.equal(body.revision, 1)
    return { data: { book: { ...book, revision: 2 }, transactions: [txn] } }
  })
  assert.equal(saved.revision, 2)
  assert.equal(storage.getItem(key), null)
  assert.ok(storage.getItem('ledger:3:realtime_migration_backup_1'))
  assert.equal(storage.getItem('realtime_pending_txns'), 'other')
})
