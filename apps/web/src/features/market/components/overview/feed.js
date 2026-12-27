import { onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'

// Each panel can refresh or fail independently. Never apply a late market response.
export function useFeed(fetch, interval = 60000, key) {
  const result = shallowRef(null)
  const loading = ref(false)
  const failed = ref(false)
  let generation = 0
  let timer
  async function refresh() {
    const current = ++generation
    loading.value = true
    try {
      const { data } = await fetch()
      if (current !== generation) return
      if (data.success || !result.value) result.value = data
      failed.value = !data.success
    } catch {
      if (current === generation) failed.value = true
    } finally {
      if (current === generation) loading.value = false
    }
  }
  if (key)
    watch(key, () => {
      result.value = null
      failed.value = false
      refresh()
    })
  const poll = () => {
    if (!document.hidden && !loading.value) refresh()
  }
  onMounted(() => {
    refresh()
    timer = setInterval(poll, interval)
    document.addEventListener('visibilitychange', poll)
  })
  onUnmounted(() => {
    generation++
    clearInterval(timer)
    document.removeEventListener('visibilitychange', poll)
  })
  return { result, loading, failed, refresh }
}

export function signed(n, digits = 2) {
  return n == null ? '—' : (n > 0 ? '+' : '') + n.toFixed(digits)
}
export function direction(n) {
  return n > 0 ? 'up' : n < 0 ? 'down' : 'flat'
}
export function clock(date, timeZone) {
  return new Date(date).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', timeZone })
}
