// Legacy pending orders may be stored twice, or only in the queue.
export function legacyEntries(records = [], queue = []) {
  if (!Array.isArray(records) || !Array.isArray(queue)) throw new Error('交易备份格式错误')
  const entries = records.map(r => ({ ...r, id: r.id || r.txnId }))
  for (const txn of queue) {
    const prior = entries.find(r => r.id === txn.id || r.txnId === txn.id)
    const field = txn.type === 'buy' ? 'amount' : 'share'
    if (prior) {
      if (prior.type !== txn.type || prior.tradeDate !== txn.tradeDate || prior.fundCode !== txn.fundCode ||
        prior[field] !== Number(txn.inputValue)) throw new Error('挂单和流水不一致，请核对 ' + txn.id)
      continue
    }
    entries.push({ ...txn, status: 'pending', [field]: Number(txn.inputValue) })
  }
  return entries
}

export async function migrateJournal(storage, book, write) {
  const prefix = 'ledger:' + book.id + ':realtime_'
  const keys = ['trade_records', 'pending_txns'].map(k => prefix + k)
  const raw = keys.map(k => storage.getItem(k))
  if (raw.every(v => v === null)) return book
  const entries = legacyEntries(...raw.map(v => v === null ? [] : JSON.parse(v)))
  let saved = book
  if (entries.length) {
    const { data } = await write(book.id, { action: 'migrate', entries, revision: book.revision })
    const ids = new Set(data?.transactions?.map(t => t.id))
    if (data?.book?.id !== book.id || !Number.isInteger(data.book.revision) || data.book.revision < book.revision ||
      entries.some(t => !ids.has(t.id))) throw new Error('数据库未确认全部流水')
    saved = data.book
  }
  if (keys.some((k, i) => storage.getItem(k) !== raw[i])) throw new Error('浏览器交易已变化，请重新加载')
  storage.setItem(prefix + 'migration_backup_' + book.revision, JSON.stringify(raw))
  keys.forEach(k => storage.removeItem(k))
  return saved
}
