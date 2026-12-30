import { tradingDate } from '../../../../shared/dates.js'
import { computed, ref } from 'vue'
import { getFundNavByDate, hasExactNavForDate, isTradeDatePending } from './quotes.js'
import { remainingShares, settleQueue } from './settlement.js'

export function useTrades(props, funds, holdings, write) {
  const todayDate = ref(tradingDate())

  // 持仓弹窗
  const holdingModal = ref({ open: false, fund: null })
  const tradeForm = ref({ type: 'buy', inputValue: '', tradeDate: todayDate.value })
  const tradeRecords = computed(() => props.transactions.filter(t => t.kind === 'fund'))
  const pendingTxns = computed(() => tradeRecords.value.filter(t => t.status === 'pending')
    .map(t => ({ ...t, inputValue: t.type === 'buy' ? t.amount : t.share })))
  const tradeHistoryModal = ref({ open: false, fund: null })
  const showPending = ref(false)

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

  const getTradeStatusText = status => ({ pending: '挂起', cancelled: '已撤单', settled: '已结算' })[status]
  const getFundTradeRecords = fund => tradeRecords.value.filter(r => r.fundCode === fund?.code)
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
    if (!date || date > tradingDate()) return 0
    if (date !== tradingDate() && !hasExactNavForDate(fund, date)) return 0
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

  const genTxnId = () => 'txn_' + Date.now() + '_' + Math.random().toString(36).slice(2)
  const saveTrade = async () => {
    const fund = holdingModal.value.fund
    if (!fund || !canSubmitTrade()) return
    const { type, tradeDate, inputValue } = tradeForm.value
    const status = isTradeDatePending(fund, tradeDate) ? 'pending' : 'settled'
    const entry = buildTradeRecord(fund, type, Number(inputValue), getTradeNav(), tradeDate, status)
    if (await write('record', [entry])) closeHoldingModal()
  }
  const settling = ref(null)
  const cancelPendingTxn = id => settling.value !== id && write('cancel', [{ id }])
  const settlePendingTxnsIfReady = () => settleQueue(
    ref([...pendingTxns.value].reverse()), settling,
    txn => {
      if (!pendingTxns.value.some(t => t.id === txn.id)) return false
      const fund = funds.value.find(f => f.code === txn.fundCode)
      if (!fund || !hasExactNavForDate(fund, txn.tradeDate)) return false
      const nav = getFundNavByDate(fund, txn.tradeDate)
      return nav > 0 && write('settle', [{ id: txn.id, tradeDate: txn.tradeDate, nav }])
    }, () => {}
  )

  return {
    todayDate, holdingModal, tradeForm, pendingTxns, tradeRecords, tradeHistoryModal, showPending,
    getFundTradeRecords, getTradeStatusText, openTradeModal, openTradeHistory, closeTradeHistory,
    closeHoldingModal, getTradeNav, getTradeResultShares, canSubmitTrade, submitButtonText,
    saveTrade, cancelPendingTxn, settlePendingTxnsIfReady, settling
  }
}
