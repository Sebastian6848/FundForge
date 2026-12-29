import { tradingDate } from '../../../../shared/dates.js'
import { ref } from 'vue'
import { getCurrentPrice, getFundNavByDate, hasExactNavForDate, isTradeDatePending } from './quotes.js'
import { remainingShares, settleQueue } from './settlement.js'

export function useTrades(storage, funds, holdings, commit) {
  const todayDate = ref(tradingDate())

  // 持仓弹窗
  const holdingModal = ref({ open: false, fund: null })
  const tradeForm = ref({ type: 'buy', inputValue: '', tradeDate: todayDate.value })
  const pendingTxns = ref([])   // 挂起交易列表
  const tradeRecords = ref([])
  const tradeHistoryModal = ref({ open: false, fund: null })
  const showPending = ref(false)
  const saveTradeRecords = () => {
    storage.setItem('realtime_trade_records', JSON.stringify(tradeRecords.value))
  }

  const buildTradeRecord = (fund, type, inputValue, nav, tradeDate, status = 'settled', txnId = '') => {
    const amount = type === 'buy' ? inputValue : inputValue * nav
    const share = type === 'buy' ? inputValue / nav : inputValue
    return {
      id: txnId || genTxnId(),
      txnId,
      fundCode: fund.code,
      fundName: fund.name || fund.code,
      type,
      tradeDate,
      amount: Number.isFinite(amount) ? amount : 0,
      share: Number.isFinite(share) ? share : 0,
      nav,
      status,
      createdAt: new Date().toISOString(),
      settledAt: status === 'settled' ? new Date().toISOString() : ''
    }
  }

  const upsertTradeRecord = (record) => {
    const idx = tradeRecords.value.findIndex(r => r.id === record.id || (record.txnId && r.txnId === record.txnId))
    if (idx >= 0) {
      const next = [...tradeRecords.value]
      next[idx] = { ...next[idx], ...record }
      tradeRecords.value = next
    } else {
      tradeRecords.value = [record, ...tradeRecords.value]
    }
    saveTradeRecords()
  }

  const removeTradeRecordByTxnId = (txnId) => {
    tradeRecords.value = tradeRecords.value.filter(r => r.txnId !== txnId)
    saveTradeRecords()
  }

  const getTradeStatusText = (status) => status === 'pending' ? '挂起' : '已更新'

  const getLegacyPendingRecord = (txn, fund) => {
    const nav = Number(txn.nav) || getFundNavByDate(fund, txn.tradeDate) || getCurrentPrice(fund)
    return buildTradeRecord(fund, txn.type, Number(txn.inputValue) || 0, nav || 0, txn.tradeDate, 'pending', txn.id)
  }

  const getFundTradeRecords = (fund) => {
    if (!fund?.code) return []
    const records = tradeRecords.value.filter(r => r.fundCode === fund.code)
    const recordedTxnIds = new Set(records.map(r => r.txnId).filter(Boolean))
    const legacyPending = pendingTxns.value
      .filter(txn => txn.fundCode === fund.code && !recordedTxnIds.has(txn.id))
      .map(txn => getLegacyPendingRecord(txn, fund))
    return [...records, ...legacyPending].sort((a, b) => {
      const aTime = a.createdAt || a.tradeDate || ''
      const bTime = b.createdAt || b.tradeDate || ''
      return String(bTime).localeCompare(String(aTime))
    })
  }
  // 持仓弹窗
  const openHoldingModal = (fund) => {
    todayDate.value = tradingDate()
    holdingModal.value = { open: true, fund }
    tradeForm.value = { type: 'buy', inputValue: '', tradeDate: todayDate.value }
  }

  const openTradeHistory = (fund) => {
    tradeHistoryModal.value = { open: true, fund }
  }

  const closeTradeHistory = () => {
    tradeHistoryModal.value = { open: false, fund: null }
  }

  const openTradeModal = (fund, type) => {
    openHoldingModal(fund)
    tradeForm.value.type = type
  }
  const closeHoldingModal = () => {
    holdingModal.value = { open: false, fund: null }
  }
  // 获取交易净值（根据所选交易日期从净值走势中查找）
  const getTradeNav = () => {
    const fund = holdingModal.value.fund
    if (!fund) return 0
    const date = tradeForm.value.tradeDate
    if (!date) return 0
    return getFundNavByDate(fund, date)
  }

  // 计算交易后总份额
  const getTradeResultShares = () => {
    const nav = getTradeNav()
    const inputValue = parseFloat(tradeForm.value.inputValue) || 0
    if (nav <= 0 || inputValue <= 0) return holdings.value[holdingModal.value.fund?.code]?.share || 0
    const currentShares = holdings.value[holdingModal.value.fund?.code]?.share || 0

    if (tradeForm.value.type === 'buy') {
      // 买入：金额 / 净值 = 所得份额
      const tradeShares = inputValue / nav
      return currentShares + tradeShares
    } else {
      // 卖出：直接扣除份额
      return remainingShares(currentShares, inputValue)
    }
  }

  // 判断是否可以提交交易
  const canSubmitTrade = () => {
    const inputValue = parseFloat(tradeForm.value.inputValue)
    if (!inputValue || inputValue <= 0) return false
    if (getTradeNav() <= 0) return false
    if (getTradeResultShares() < 0) return false
    return true
  }

  // 提交按钮文字
  const submitButtonText = () => {
    const fund = holdingModal.value.fund
    const pending = isTradeDatePending(fund, tradeForm.value.tradeDate)
    const base = tradeForm.value.type === 'buy' ? '加仓' : '减仓'
    return pending ? `确认${base}并挂起` : `确认${base}`
  }

  // 结算一笔交易（直接更新持仓）
  const settleTrade = async (fund, type, inputValue, nav, tradeDate, txnId = '') => {
    const newHoldings = { ...holdings.value }
    const h = newHoldings[fund.code] || { share: 0, cost: 0, buy_date: '' }

    if (type === 'buy') {
      const tradeShares = inputValue / nav
      const newTotalShares = h.share + tradeShares
      const newAvgCost = h.share > 0
        ? (h.share * h.cost + inputValue) / newTotalShares
        : nav
      newHoldings[fund.code] = {
        share: newTotalShares,
        cost: newAvgCost,
      }
    } else {
      // 卖出：inputValue 是份额
      const newTotalShares = remainingShares(h.share, inputValue)
      if (newTotalShares < 0) return false
      if (newTotalShares === 0) {
        delete newHoldings[fund.code]
      } else {
        newHoldings[fund.code] = {
          share: newTotalShares,
          cost: h.cost,
        }
      }
    }

    if (!await commit(newHoldings)) return false

    upsertTradeRecord(buildTradeRecord(fund, type, inputValue, nav, tradeDate, 'settled', txnId))
    return true
  }

  // 生成唯一 ID
  const genTxnId = () => {
    return 'txn_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8)
  }

  // 保存加减仓交易
  const saveTrade = async () => {
    const fund = holdingModal.value.fund
    if (!fund || !canSubmitTrade()) return

    const inputValue = parseFloat(tradeForm.value.inputValue)
    const nav = getTradeNav()
    const tradeDate = tradeForm.value.tradeDate
    const type = tradeForm.value.type

    // 判断是否挂起
    if (isTradeDatePending(fund, tradeDate)) {
      // 挂起交易
      const txnId = genTxnId()
      const txn = {
        id: txnId,
        fundCode: fund.code,
        fundName: fund.name || fund.code,
        type,
        tradeDate,
        inputValue,
        nav,
        createdAt: new Date().toISOString()
      }
      upsertTradeRecord(buildTradeRecord(fund, type, inputValue, nav, tradeDate, 'pending', txnId))
      pendingTxns.value.push(txn)
      storage.setItem('realtime_pending_txns', JSON.stringify(pendingTxns.value))
      closeHoldingModal()
      return
    }

    // 不挂起，直接结算
    if (await settleTrade(fund, type, inputValue, nav, tradeDate)) closeHoldingModal()
  }

  // 取消挂起交易
  const cancelPendingTxn = (txnId) => {
    if (settling.value === txnId) return
    pendingTxns.value = pendingTxns.value.filter(t => t.id !== txnId)
    storage.setItem('realtime_pending_txns', JSON.stringify(pendingTxns.value))
    removeTradeRecordByTxnId(txnId)
  }

  const settling = ref(null)
  const settlePendingTxnsIfReady = () => settleQueue(
    pendingTxns, settling,
    txn => {
      const fund = funds.value.find(f => f.code === txn.fundCode)
      if (!fund || !hasExactNavForDate(fund, txn.tradeDate)) return false
      const nav = getFundNavByDate(fund, txn.tradeDate)
      return nav > 0 && settleTrade(fund, txn.type, txn.inputValue, nav, txn.tradeDate, txn.id)
    },
    () => storage.setItem('realtime_pending_txns', JSON.stringify(pendingTxns.value))
  )

  return {
    todayDate, holdingModal, tradeForm, pendingTxns, tradeRecords, tradeHistoryModal, showPending,
    getFundTradeRecords, getTradeStatusText, openTradeModal, openTradeHistory, closeTradeHistory,
    closeHoldingModal, getTradeNav, getTradeResultShares, canSubmitTrade, submitButtonText,
    saveTrade, cancelPendingTxn, settlePendingTxnsIfReady, saveTradeRecords, settling
  }
}
