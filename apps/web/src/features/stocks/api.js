import { ref, toValue, watch } from 'vue'
import client from '../../shared/api/client'

export const stockOverview = (params, signal) => client.get('/stock/overview', { params, signal })

export const searchStocks = (q, signal) =>
  client.get('/stock/search', { params: { q }, signal, timeout: 12000 })

// Each panel owns its request. A slow statement provider must not delay the chart.
export function useStockData(props, path, params = () => ({})) {
  const response = ref(null)
  const pending = ref(false)
  const failed = ref(false)
  const revision = ref(0)
  watch(
    [() => props.code, params, () => props.refresh, revision],
    async ([code, query, refresh, retry], previous, cleanup) => {
      const controller = new AbortController()
      cleanup(() => controller.abort())
      const reload = previous.length && (refresh !== previous[2] || retry !== previous[3])
      if (!reload || code !== previous[0] || JSON.stringify(query) !== JSON.stringify(previous[1]))
        response.value = null
      pending.value = true
      failed.value = false
      try {
        const { data } = await client.get('/stock/' + encodeURIComponent(code) + '/' + toValue(path), {
          params: { ...query, refresh: reload ? 1 : 0 },
          signal: controller.signal,
          timeout: 45000
        })
        if (!controller.signal.aborted) response.value = data
      } catch {
        if (!controller.signal.aborted) failed.value = true
      } finally {
        if (!controller.signal.aborted) pending.value = false
      }
    },
    { immediate: true }
  )
  return { response, pending, failed, retry: () => revision.value++ }
}

export const source = (key) =>
  ({
    tencent: '腾讯财经',
    sina: '新浪财经',
    eastmoney: '东方财富',
    nasdaq: 'Nasdaq',
    cninfo: '巨潮资讯',
    ths: '同花顺',
    yfinance: 'Yahoo Finance',
    stockanalysis: 'Stock Analysis',
    tradingview: 'TradingView',
    akshare_sina: '新浪财经',
    baostock: 'BaoStock'
  })[key] || key

export const fmt = (n, digits = 2) =>
  n == null
    ? '—'
    : n.toLocaleString('zh-CN', { minimumFractionDigits: digits, maximumFractionDigits: digits })
export const price = (n) =>
  n == null ? '—' : n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 5 })
export const compact = (n) =>
  n == null
    ? '—'
    : Math.abs(n) >= 1e12
      ? fmt(n / 1e12) + '万亿'
      : Math.abs(n) >= 1e8
        ? fmt(n / 1e8) + '亿'
        : Math.abs(n) >= 1e4
          ? fmt(n / 1e4) + '万'
          : price(n)
export const pct = (n) => (n == null ? '—' : fmt(n) + '%')
export const signed = (n) => (n > 0 ? '+' : '') + price(n)
export const tone = (n) => (n > 0 ? 'ui-text-up' : n < 0 ? 'ui-text-down' : '')
export const mainland = (code) => /^(sh|sz|bj)\d{6}$/i.test(code)
export const displayCode = (code) =>
  mainland(code) ? code.slice(2) + '.' + code.slice(0, 2).toUpperCase() : code
export const choices = (entries) => Object.entries(entries).map(([value, label]) => ({ value, label }))
