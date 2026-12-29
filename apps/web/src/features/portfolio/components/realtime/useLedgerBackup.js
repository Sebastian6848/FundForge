import { tradingDate } from '../../../../shared/dates.js'
import { restoreHoldings } from '../../positions.js'

export function useLedgerBackup({
  funds, holdings, pendingTxns, tradeRecords, saveTradeRecords, fundOrder, portfolioGroups,
  fundGroupMap, commit, storage, refreshAll
}) {
  const hasLegacy = !!(localStorage.getItem('realtime_holdings') || localStorage.getItem('realtime_trade_records'))
  const exportData = () => {
    const payload = {
      funds: funds.value,
      holdings: holdings.value,
      pendingTxns: pendingTxns.value,
      tradeRecords: tradeRecords.value,
      fundOrder: fundOrder.value,
      portfolioGroups: portfolioGroups.value,
      fundGroupMap: fundGroupMap.value,
      exportedAt: new Date().toISOString()
    }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `fundforge-realtime-${tradingDate()}.json`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  const importLegacy = async () => {
    try {
      const read = key => JSON.parse(localStorage.getItem('realtime_' + key) || '[]')
      const old = read('funds')
      const restored = restoreHoldings({ funds: old, holdings: read('holdings') })
      const additions = Object.keys(restored).filter(code => !holdings.value[code])
      const records = read('trade_records').filter(r => r.status !== 'pending' && !tradeRecords.value.some(t => t.id === r.id))
      if (!confirm('向当前账本补入 ' + additions.length + ' 只持仓和 ' + records.length + ' 条浏览器交易记录？已有持仓保持不变，旧挂单不会自动执行。')) return
      const list = [...funds.value]
      for (const f of old) if (!list.some(item => item.code === f.code)) list.push(f)
      for (const code of additions) if (!list.some(item => item.code === code)) list.push({ code, name: code })
      if (additions.length && !await commit({ ...restored, ...holdings.value }, list)) return
      funds.value = list
      tradeRecords.value.push(...records)
      saveTradeRecords()
      storage.setItem('realtime_funds', JSON.stringify(list))
      refreshAll()
    } catch (e) { alert('导入失败，' + e.message) }
  }

  const importData = async (event) => {
    const file = event?.target?.files?.[0]
    if (!file) return
    try {
      const text = await file.text()
      const parsed = JSON.parse(text)
      if (!Array.isArray(parsed.funds) || !parsed.holdings) throw new Error('备份缺少基金或持仓')
      const next = restoreHoldings(parsed)
      if (Object.keys(next).some(code => !parsed.funds.some(f => f.code === code))) throw new Error('备份缺少持仓对应的基金')
      if (!confirm('用备份替换当前账本的全部基金持仓和浏览器交易数据？')) return
      if (!await commit(next, parsed.funds)) return
      if (Array.isArray(parsed.funds)) {
        funds.value = parsed.funds
        storage.setItem('realtime_funds', JSON.stringify(parsed.funds))
      }
      if (Array.isArray(parsed.pendingTxns)) {
        pendingTxns.value = parsed.pendingTxns
        storage.setItem('realtime_pending_txns', JSON.stringify(parsed.pendingTxns))
      }
      if (Array.isArray(parsed.tradeRecords)) {
        tradeRecords.value = parsed.tradeRecords
        storage.setItem('realtime_trade_records', JSON.stringify(parsed.tradeRecords))
      }
      if (Array.isArray(parsed.fundOrder)) {
        fundOrder.value = parsed.fundOrder
        storage.setItem('realtime_fund_order', JSON.stringify(parsed.fundOrder))
      }
      if (Array.isArray(parsed.portfolioGroups)) {
        portfolioGroups.value = parsed.portfolioGroups
        storage.setItem('realtime_portfolio_groups', JSON.stringify(parsed.portfolioGroups))
      }
      if (parsed.fundGroupMap && typeof parsed.fundGroupMap === 'object') {
        fundGroupMap.value = parsed.fundGroupMap
        storage.setItem('realtime_fund_group_map', JSON.stringify(parsed.fundGroupMap))
      }
      refreshAll()
    } catch (error) {
      alert('导入失败，' + error.message)
    } finally {
      event.target.value = ''
    }
  }

  return {
    hasLegacy, exportData, importData, importLegacy
  }
}
