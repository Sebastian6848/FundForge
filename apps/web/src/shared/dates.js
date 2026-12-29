const chinaDate = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' })
export const tradingDate = (date = new Date()) => chinaDate.format(date)

export const getDateText = (value) => {
  if (!value) return ''
  const text = String(value)
  const matched = text.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
  if (matched) {
    return `${matched[1]}-${String(matched[2]).padStart(2, '0')}-${String(matched[3]).padStart(2, '0')}`
  }
  return ''
}
