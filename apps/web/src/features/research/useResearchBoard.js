import { computed, ref, shallowRef, watch } from 'vue'
import { researchAPI } from './api'

const freshFor = 30 * 60 * 1000
const maxAge = 24 * 60 * 60 * 1000
const pending = new Map()

function read(key, section) {
  if (!key) return null
  try {
    const entry = JSON.parse(sessionStorage.getItem(key))
    const age = Date.now() - entry?.time
    const rows = section === 'overlap' ? entry?.data?.items : entry?.data?.cards
    if (age >= 0 && age < maxAge && Array.isArray(rows) && rows.length) return entry
    sessionStorage.removeItem(key)
  } catch {
    // Storage may be disabled or contain a response from an older app version.
  }
  return null
}

// Cached requests can finish after a tab switch. Reuse the same promise on return.
function fetchOnce(key, request) {
  if (pending.has(key)) return pending.get(key)
  const promise = request().then(({ data }) => {
    const entry = { data, time: Date.now() }
    if ((data.cards?.length && !data.missing?.length) || data.items?.length) {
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

  watch([query, refresh], async ([params, revision], previous, cleanup) => {
    const controller = new AbortController()
    const { signal } = controller
    cleanup(() => controller.abort())
    loading.value = false
    error.value = ''
    board.value = null
    timestamp.value = null
    if (!params) return

    const [section, category, period] = params
    const key = ['fund-dashboard', 'overlap'].includes(section)
      ? 'fundforge:research:v1:' + params.join(':') : null
    const manual = revision !== previous[1] && revision > 0
    const cached = read(key, section)
    if (cached) {
      board.value = cached.data
      timestamp.value = cached.time
      if (!manual && Date.now() - cached.time < freshFor) return
    }

    loading.value = true
    try {
      const request = () => section === 'overlap'
        ? researchAPI.getOverlap(category, period)
        : researchAPI.getBoard(section, key ? undefined : signal)
      const { data, time } = key ? await fetchOnce(key, request) : await request()
      if (signal.aborted) return
      if (data.cards?.length || data.items?.length) {
        board.value = data
        timestamp.value = time
      } else {
        error.value = '未获取到有效数据，请稍后重试。'
      }
    } catch (err) {
      if (!signal.aborted) error.value = err.response?.data?.error || '网络请求失败，请稍后重试。'
    } finally {
      if (!signal.aborted) loading.value = false
    }
  }, { immediate: true })

  return { board, loading, error, cachedAt, refresh }
}
