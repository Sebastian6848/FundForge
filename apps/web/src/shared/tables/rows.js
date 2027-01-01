export function sortRows(rows, key, desc) {
  if (!key) return rows
  return [...rows].sort((a, b) => {
    const x = a[key],
      y = b[key]
    if (x == null || y == null) return Number(x == null) - Number(y == null)
    const order =
      typeof x === 'number' && typeof y === 'number'
        ? x - y
        : String(x).localeCompare(String(y), 'zh-CN', { numeric: true })
    return desc ? -order : order
  })
}

export function maxima(rows, key, group) {
  const result = new Map()
  for (const row of rows) {
    const id = group ? row[group] : ''
    if (Number.isFinite(row[key])) result.set(id, Math.max(result.get(id) || 0, Math.abs(row[key])))
  }
  return result
}

// Keep the original column order. Priority only determines which fields fit.
export function fitColumns(keys, widths, available, priority = []) {
  const order = new Set([keys[0], ...priority, ...keys])
  const shown = new Set()
  for (const key of order) {
    const index = keys.indexOf(key)
    if (index < 0 || (shown.size >= 2 && widths[index] > available)) continue
    shown.add(index)
    available -= widths[index]
  }
  return shown
}
