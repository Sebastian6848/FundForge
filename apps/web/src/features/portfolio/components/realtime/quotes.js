import { navSeries } from '../../positions.js'
import { getDateText, tradingDate } from '../../../../shared/dates.js'

export const hasFreshEstimate = fund => !!fund?.gsz

export const getCurrentPrice = fund => fund?.gsz || getLatestPublishedPrice(fund)

export const getLatestPublishedPrice = (fund) => {
  const nav = parseFloat(fund?.dwjz)
  return Number.isFinite(nav) && nav > 0 ? nav : 0
}

// History is only for charts and dated trades. It must never override a live quote.
export function applyFundQuote(fund, quote) {
  return {
    ...fund,
    dwjz: quote?.net_worth ?? null,
    jzrq: quote?.net_worth_date || '',
    gsz: quote?.estimated ? quote.price : null,
    gztime: quote?.stamp || '',
    gszzl: quote?.change_pct ?? null
  }
}

export const getFundTrendSeries = fund => navSeries(Array.isArray(fund?.netWorthTrend) ? fund.netWorthTrend : [])

export const getFundNavByDate = (fund, dateStr) => {
  if (dateStr && dateStr === getDateText(fund?.jzrq)) return getLatestPublishedPrice(fund)
  const trend = getFundTrendSeries(fund)
  if (!trend.length) return parseFloat(fund?.dwjz) || 0
  const target = String(dateStr || '').slice(0, 10)
  if (!target) return parseFloat(fund?.dwjz) || trend[trend.length - 1].nav || 0

  let matched = null
  for (const point of trend) {
    if (point.date <= target) {
      matched = point
    } else {
      break
    }
  }
  return matched?.nav || parseFloat(fund?.dwjz) || trend[trend.length - 1].nav || 0
}

// 判断净值走势中是否有精确匹配 dateStr 的净值数据点
export const hasExactNavForDate = (fund, dateStr) => {
  if (dateStr && dateStr === getDateText(fund?.jzrq) && getLatestPublishedPrice(fund)) return true
  const trend = getFundTrendSeries(fund)
  if (!trend.length) return false
  const target = String(dateStr || '').slice(0, 10)
  if (!target) return false
  return trend.some(p => p.date === target)
}

// 判断交易是否应挂起（当日净值尚未公布）
export const isTradeDatePending = (fund, tradeDate) => {
  if (!fund || !tradeDate) return false
  const today = tradingDate()
  if (tradeDate !== today) return false
  return !hasExactNavForDate(fund, tradeDate)
}
