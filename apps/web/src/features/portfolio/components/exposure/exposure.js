const palette = ['#3678ed', '#0ba697', '#9166e5', '#e99727', '#db629c', '#299fc7', '#778c39', '#e17052', '#6264cc', '#3da673']
const currency = new Intl.NumberFormat('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const money = value => currency.format(value)
export const keyOf = part => part.kind === 'stock' ? 'direct' : part.code
export const sourceName = part => part.kind === 'stock' ? '直接持股' : part.name

export function stockRows(exposure, filter) {
  return exposure.map((row, i) => {
    // Count distinct funds across the whole book before narrowing to a source.
    const fundCount = new Set(row.parts.filter(p => p.kind === 'fund').map(p => p.code)).size
    const parts = row.parts.filter(part => !filter || filter === keyOf(part))
    const value = filter ? parts.reduce((sum, p) => sum + p.value, 0) : row.value
    const color = palette[i] || `hsl(${(i * 137.508) % 360} 60% 53%)`
    return { ...row, parts, value, color, fundCount }
  }).filter(row => row.parts.length).sort((a, b) => b.value - a.value)
}

export function flowLayout(rows, maxAmount) {
  const sources = new Map()
  const edges = []
  rows.forEach((stock, index) => {
    for (const part of stock.parts) {
      const key = keyOf(part)
      if (!sources.has(key)) sources.set(key, { key, label: sourceName(part), value: 0, links: [] })
      const source = sources.get(key)
      source.value += part.value
      const edge = { key, stock, index, part }
      source.links.push(edge)
      edges.push(edge)
    }
  })
  const height = Math.max(210, sources.size * 84, rows.length * 60)
  const left = [...sources.values()]
  const center = (i, count) => height * (i + 0.5) / count
  left.forEach((source, i) => {
    source.y = center(i, left.length)
    source.links.forEach((edge, j) => {
      const start = source.y + (j - (source.links.length - 1) / 2) * Math.min(14, 42 / Math.max(1, source.links.length - 1))
      const siblings = edge.stock.parts
      const offset = siblings.indexOf(edge.part) - (siblings.length - 1) / 2
      const end = center(edge.index, rows.length) + offset * Math.min(12, 30 / Math.max(1, siblings.length - 1))
      edge.path = `M0 ${start} C450 ${start} 550 ${end} 1000 ${end}`
      edge.width = 1.5 + 10 * Math.sqrt(edge.part.value / (maxAmount || 1))
    })
  })
  return { height, left, edges, right: rows.map((r, i) => ({ ...r, y: center(i, rows.length) })) }
}
