const definitions = {
  income: [
    ['毛利率', 'gross_profit', 'revenue'],
    ['营业利润率', 'operating_income', 'revenue'],
    ['净利率', 'net_income', 'revenue'],
    ['研发费用率', 'research_and_development', 'revenue']
  ],
  balance_sheet: [
    ['资产负债率', 'total_liabilities', 'total_assets'],
    ['现金占总资产', 'cash', 'total_assets'],
    ['存货占总资产', 'inventory', 'total_assets'],
    ['应收款占总资产', 'receivables', 'total_assets']
  ],
  cash_flow: [
    ['资本支出 / 经营现金流', 'capital_expenditure', 'operating_cash_flow'],
    ['已付股利 / 经营现金流', 'dividends_paid', 'operating_cash_flow']
  ]
}

export function ratios(rows, section) {
  return definitions[section].map(([name, numerator, denominator]) => ({
    name,
    data: rows.map(row => {
      let n = row[section]?.[numerator]
      const d = row[section]?.[denominator]
      if (!Number.isFinite(d) || d <= 0) return null
      if (numerator === 'gross_profit' && n == null && Number.isFinite(row.income.cost_of_revenue)) {
        n = d - row.income.cost_of_revenue
      }
      if (!Number.isFinite(n)) return null
      return (section === 'cash_flow' ? Math.abs(n) : n) / d * 100
    })
  })).filter(series => series.data.some(n => n !== null))
}

// The caller supplies one statement and reporting frequency at a time.
export function annualChange(rows, section, key) {
  return rows.map(row => {
    const date = row.period_end
    const value = row[section]?.[key]
    if (!row.currency || !date || !Number.isFinite(value)) return null
    const prior = String(Number(date.slice(0, 4)) - 1) + date.slice(4)
    const base = rows.find(r => r.currency === row.currency && r.period_end === prior)?.[section]?.[key]
    return Number.isFinite(base) && base > 0 ? (value - base) / base * 100 : null
  })
}
