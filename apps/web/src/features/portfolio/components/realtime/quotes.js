import { navSeries, publishedNav } from '../../positions.js'
import { getDateText, tradingDate } from '../../../../shared/dates.js'

export const hasFreshEstimate = (fund) => {
  const estimate = Number(fund?.gsz)
  if (!Number.isFinite(estimate) || estimate <= 0) return false
  const estimateDate = getDateText(fund?.gztime)
  const navDate = getDateText(fund?.jzrq)
  return !!estimateDate && !!navDate && estimateDate > navDate
}

export const getCurrentPrice = (fund) => {
  const estimate = parseFloat(fund?.gsz)
  if (hasFreshEstimate(fund) && Number.isFinite(estimate) && estimate > 0) return estimate
  const nav = parseFloat(fund?.dwjz)
  return Number.isFinite(nav) && nav > 0 ? nav : 0
}

export const getLatestPublishedPrice = (fund) => {
  const nav = parseFloat(fund?.dwjz)
  return Number.isFinite(nav) && nav > 0 ? nav : 0
}

export const mapFundDetailToRealtime = (detail, fallbackCode) => {
  const realtime = detail?.realtime_estimate || {}
  const basic = detail?.basic_info || {}
  const changeNum = Number(realtime.estimate_change ?? NaN)
  const { trend, latestOfficialNav, effectiveNavDate, previousTrendNav } = publishedNav(detail)
  const realtimeEstimateDate = getDateText(realtime.estimate_time)
  const shouldUseEstimateChange = Number(realtime.estimate_value) > 0 && !!realtimeEstimateDate && !!effectiveNavDate && realtimeEstimateDate > effectiveNavDate
  const estimatedNav = Number(realtime.estimate_value)
  const baseOfficialNav = latestOfficialNav?.nav ?? Number(realtime.net_worth)
  const estimateChangeFromNav = shouldUseEstimateChange
    && Number.isFinite(estimatedNav)
    && Number.isFinite(baseOfficialNav)
    && baseOfficialNav > 0
      ? ((estimatedNav - baseOfficialNav) / baseOfficialNav) * 100
      : null
  const officialChange = baseOfficialNav > 0 && previousTrendNav?.nav
    ? ((baseOfficialNav - previousTrendNav.nav) / previousTrendNav.nav) * 100
    : null
  return {
    code: realtime.fund_code || basic.fund_code || fallbackCode,
    name: realtime.name || basic.fund_name || fallbackCode,
    dwjz: latestOfficialNav ? String(latestOfficialNav.nav) : realtime.net_worth,
    prevDwjz: previousTrendNav?.nav ? String(previousTrendNav.nav) : realtime.net_worth,
    gsz: realtime.estimate_value,
    gztime: realtime.estimate_time,
    jzrq: latestOfficialNav ? latestOfficialNav.date : realtime.net_worth_date,
    gszzl: shouldUseEstimateChange
      ? (Number.isFinite(estimateChangeFromNav) ? estimateChangeFromNav : (Number.isFinite(changeNum) ? changeNum : null))
      : (Number.isFinite(officialChange)
        ? officialChange
        : (Number.isFinite(changeNum) ? changeNum : null)),
    netWorthTrend: trend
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
