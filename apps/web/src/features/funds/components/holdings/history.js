// Changes are measured between adjacent disclosures, before sorting.
export function historyTable(categories, series, holder) {
  const main =
    series.find((s) => (holder ? s.name.includes('机构') : s.name.includes('股票'))) ||
    series.find((s) => s.name !== '净资产')
  const name = main?.name?.replace(/比例$/, '') || ''
  const columns = [['date', '报告期']]
  if (main) columns.push([main.name, name, 'ratio'], ['delta', name + '变动 / 点', 'delta'])
  for (const s of series) {
    if (s === main) continue
    columns.push(
      s.name === '净资产'
        ? [s.name, '净资产 / 亿', 'number']
        : [s.name, s.name.replace(/比例$/, ''), 'ratio'],
    )
  }
  const rows = categories.map((date, i) => {
    const current = main?.data[i],
      previous = main?.data[i - 1]
    return {
      date,
      ...Object.fromEntries(series.map((s) => [s.name, s.data[i]])),
      delta: Number.isFinite(current) && Number.isFinite(previous) ? current - previous : null,
    }
  })
  return {
    columns,
    rows,
    priority: [main?.name, ...series.filter(s => s.name !== '净资产').map(s => s.name), 'delta'],
    primary: main?.name || series[0]?.name,
  }
}

// Daily estimates and disclosed assets have separate timelines and units.
export function positionHistory(points) {
  const byDate = new Map()
  for (const { date, position_percentage: value } of points || []) {
    if (date && Number.isFinite(value) && value >= 0) byDate.set(date, value)
  }
  return [...byDate].sort(([a], [b]) => a.localeCompare(b)).map(([date, value], i, sorted) => ({
    date, value, delta: i ? +(value - sorted[i - 1][1]).toFixed(4) : null,
  }))
}

export function scaleHistory(scale) {
  const data = scale?.series || []
  return (scale?.categories || []).map((date, i) => {
    const value = data[i]?.y
    const previous = data[i - 1]?.y
    const mom = parseFloat(data[i]?.mom)
    return {
      date, value, mom: Number.isFinite(mom) ? mom : null,
      delta: Number.isFinite(value) && Number.isFinite(previous) ? +(value - previous).toFixed(6) : null,
    }
  })
}
