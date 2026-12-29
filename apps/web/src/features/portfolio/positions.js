// Old backups stored the published NAV as "cost" and tracked profit separately.
export function restoreHoldings(snapshot) {
  const result = {}
  for (const [code, item] of Object.entries(snapshot.holdings || {})) {
    const share = Number(item.share)
    if (share === 0) continue
    if (!Number.isFinite(share) || share < 0) throw new Error('请核对 ' + code + ' 的持仓份额')
    const fund = snapshot.funds?.find(f => f.code === code)
    let cost = Number(item.cost)
    if (item.profit != null) {
      const prior = fund?.netWorthTrend?.find(p => p.date?.slice(0, 10) === item.profit_nav_date)
      const nav = Number(prior?.net_worth ?? prior?.y ?? prior?.value ?? fund?.dwjz)
      if (nav > 0) cost = (share * nav - Number(item.profit)) / share
    }
    if (!Number.isFinite(cost) || cost < 0) throw new Error('请核对 ' + code + ' 的持仓成本')
    result[code] = { share, cost }
  }
  return result
}

export function fundPositions(book, holdings, funds) {
  const positions = book.positions.flatMap(p => {
    if (p.kind !== 'fund') return [p]
    const h = holdings[p.code]
    return h ? [{ ...p, units: h.share, cost: h.cost }] : []
  })
  for (const [code, h] of Object.entries(holdings)) {
    if (positions.some(p => p.kind === 'fund' && p.code === code)) continue
    const name = funds.find(f => f.code === code)?.name || code
    positions.push({ kind: 'fund', code, name, units: h.share, cost: h.cost })
  }
  return positions
}

export function holdingReturn(profit, cost) {
  return cost > 0 ? profit / cost * 100 : null
}

export const getDateText = (value) => {
  if (!value) return ''
  const text = String(value)
  const matched = text.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
  if (matched) {
    return `${matched[1]}-${String(matched[2]).padStart(2, '0')}-${String(matched[3]).padStart(2, '0')}`
  }
  return ''
}

export function publishedNav(detail) {
  const realtime = detail?.realtime_estimate || {}
  const trend = Array.isArray(detail?.net_worth_trend) ? detail.net_worth_trend : []
  const trendNavPoints = trend
    .map(item => {
      const nav = Number(item?.net_worth ?? item?.y ?? item?.value)
      let date = item?.date ? String(item.date).slice(0, 10) : ''
      if (!date && item?.x) {
        const ts = Number(item.x)
        if (Number.isFinite(ts)) date = new Date(ts).toISOString().slice(0, 10)
      }
      return Number.isFinite(nav) && nav > 0 && date ? { date, nav } : null
    })
    .filter(Boolean)
    .sort((a, b) => a.date.localeCompare(b.date))
  const latestTrendNav = trendNavPoints[trendNavPoints.length - 1]
  const realtimeNavDate = getDateText(realtime.net_worth_date)
  const latestOfficialNav = latestTrendNav && (!realtimeNavDate || latestTrendNav.date >= realtimeNavDate)
    ? latestTrendNav
    : null
  const effectiveNavDate = latestOfficialNav?.date || realtimeNavDate
  const previousTrendNav = trendNavPoints.filter(p => p.date < effectiveNavDate).at(-1)
  const price = latestOfficialNav?.nav ?? Number(realtime.net_worth)
  return { trend, latestOfficialNav, effectiveNavDate, previousTrendNav, price }
}

export function calculatePosition(amount, profit, price, original) {
  if (![amount, profit, price].every(Number.isFinite) || amount <= 0 || price <= 0 || profit > amount) return null
  if (original && amount === Number((original.units * price).toFixed(2))) {
    const { units, cost } = original
    if (profit === Number((units * price - units * cost).toFixed(2))) return { units, cost }
    return { units, cost: (amount - profit) / units }
  }
  const units = amount / price
  return { units, cost: (amount - profit) / units }
}

// Round only for display. Intl uses half-expand for decimal ties.
const fixed = digits => new Intl.NumberFormat('zh-CN', {
  minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: false
})
const units = fixed(2)
const price = fixed(4)
const display = (format, value) => value == null || value === '' || !Number.isFinite(Number(value))
  ? '—' : format.format(value)
export const formatUnits = value => display(units, value)
export const formatPrice = value => display(price, value)
export const formatStamp = stamp => stamp?.replace('T', ' ').slice(0, 16) || ''
