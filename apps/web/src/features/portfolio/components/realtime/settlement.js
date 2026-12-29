export function remainingShares(shares, sold) {
  const remaining = shares - sold
  const tolerance = Number.EPSILON * Math.max(shares, sold) * 4
  return Math.abs(remaining) <= tolerance ? 0 : remaining
}

// 只处理本轮开始时的挂单，逐笔读取最新队列，避免覆盖等待期间的修改。
export async function settleQueue(pending, settling, settle, persist) {
  if (settling.value !== null) return
  for (const txn of [...pending.value]) {
    if (!pending.value.includes(txn)) continue
    settling.value = txn.id
    try {
      if (await settle(txn)) {
        pending.value = pending.value.filter(item => item.id !== txn.id)
        persist()
      }
    } finally {
      settling.value = null
    }
  }
}
