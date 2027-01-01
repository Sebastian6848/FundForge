// Use the last observation in the immediately preceding calendar month only.
export function monthlyChanges(points) {
  const prices = new Map()
  for (const { date, value } of points) {
    const day = String(date).replaceAll('-', '')
    if (/^\d{8}$/.test(day) && Number.isFinite(value) && value > 0) prices.set(day, value)
  }
  const months = new Map()
  let previous
  for (const day of [...prices.keys()].sort()) {
    const year = Number(day.slice(0, 4))
    const month = Number(day.slice(4, 6))
    const index = year * 12 + month
    const point = { index, date: day.replace(/(....)(..)(..)/, '$1-$2-$3'), value: prices.get(day) }
    if (previous?.index === index - 1) {
      months.set(index, { year, month, index, base: previous, days: [previous] })
    }
    const entry = months.get(index)
    if (entry) {
      entry.days.push(point)
      entry.change = (point.value / entry.base.value - 1) * 100
    }
    previous = point
  }
  return months
}
