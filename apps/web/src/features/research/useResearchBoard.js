import { computed, ref, shallowRef, watch } from 'vue'
import { researchAPI } from './api'

const minute = 60000
const lifetime = {
  pulse: minute,
  'etf-tracking': 5 * minute,
  'industry-performance': 30 * minute,
  'fund-dashboard': 30 * minute,
  overlap: 30 * minute
}
const maxAge = 24 * 60 * 60 * 1000
const pending = new Map()

function complete(section, data) {
  const rows = ['fund-dashboard', 'industry-performance'].includes(section) ? data?.cards : data?.items
  if (!Array.isArray(rows) || !rows.length) return false
  if (section === 'pulse') {
    return data.pools && Array.isArray(data.rotation) && data.captured_at &&
      !data.missing_events?.length && data.items.every(day =>
        [day.up, day.down, day.broken].every(Number.isFinite))
  }
  if (section === 'etf-tracking') return !!data.summary
  return !data.missing?.length
}

function read(key, section) {
  try {
    const entry = JSON.parse(sessionStorage.getItem(key))
    const age = Date.now() - entry?.time
    if (Number.isFinite(entry?.time) && age >= 0 && age < maxAge && complete(section, entry.data)) return entry
    sessionStorage.removeItem(key)
  } catch {
    // Storage may be disabled or contain a response from an older app version.
  }
  return null
}

// Cached requests can finish after a tab switch. Reuse the same promise on return.
function fetchOnce(key, section, request) {
  if (pending.has(key)) return pending.get(key)
  const promise = request().then(({ data }) => {
    const entry = { data, time: Date.now() }
    if (complete(section, data)) {
      try {
        sessionStorage.setItem(key, JSON.stringify(entry))
      } catch {
        // Storage limits must not prevent displaying a successful network result.
      }
    }
    return entry
  }).finally(() => pending.delete(key))
  pending.set(key, promise)
  return promise
}

export function useResearchBoard(query) {
  const board = shallowRef(null)
  const loading = ref(false)
  const error = ref('')
  const timestamp = ref(null)
  const refresh = ref(0)
  const cachedAt = computed(() => timestamp.value && new Date(timestamp.value).toLocaleString('zh-CN', {
    month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit'
  }))

  const expired = ref(0)
  watch([query, refresh, expired], async ([params, revision], previous, cleanup) => {
    let cancelled = false
    let timer
    const update = () => {
      if (!document.hidden) expired.value++
      else document.addEventListener('visibilitychange', update, { once: true })
    }
    cleanup(() => {
      cancelled = true
      clearTimeout(timer)
      document.removeEventListener('visibilitychange', update)
    })
    loading.value = false
    error.value = ''
    const manual = revision !== previous[1] && revision > 0
    const keep = params?.join(':') === previous[0]?.join(':') && Date.now() - timestamp.value < maxAge
    if (!keep) board.value = null
    if (!keep) timestamp.value = null
    if (!params) return

    const [section, category, period] = params
    const key = 'fundforge:research:v1:' + params.join(':')
    const freshFor = lifetime[section]
    const cached = read(key, section)
    if (cached && (!keep || cached.time > timestamp.value)) {
      board.value = cached.data
      timestamp.value = cached.time
      const remaining = cached.time + freshFor - Date.now()
      if (!manual && remaining > 0) {
        timer = setTimeout(update, remaining)
        return
      }
    }

    loading.value = true
    try {
      const request = () => section === 'overlap'
        ? researchAPI.getOverlap(category, period)
        : researchAPI.getBoard(section)
      const { data, time } = await fetchOnce(key, section, request)
      if (cancelled) return
      if (board.value && !complete(section, data)) {
        error.value = '更新数据不完整，保留上次结果。'
      } else if (data.cards?.length || data.items?.length) {
        board.value = data
        timestamp.value = time
      } else {
        error.value = '未获取到有效数据，请稍后重试。'
      }
    } catch (err) {
      if (!cancelled) error.value = err.response?.data?.error || '网络请求失败，请稍后重试。'
    } finally {
      if (!cancelled) {
        loading.value = false
        timer = setTimeout(update, freshFor)
      }
    }
  }, { immediate: true })

  return { board, loading, error, cachedAt, refresh }
}
