import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useRouter } from 'vue-router'

type Fund = { code: string; name: string }
type Selection = string | { CODE?: string; fund_code?: string; code?: string }

export function fundCode(value: Selection) {
  return typeof value === 'string' ? value : value?.CODE || value?.fund_code || value?.code || ''
}

export const useWorkspace = defineStore('workspace', () => {
  const router = useRouter()
  const compareFunds = ref<Fund[]>([])
  const watchlistDrawerOpen = ref(false)

  function openFund(selection: Selection) {
    const code = fundCode(selection)
    if (!code) return
    watchlistDrawerOpen.value = false
    return router.push({ name: 'fund', params: { code } })
  }

  function handleRemoveFromCompare(code: string) {
    compareFunds.value = compareFunds.value.filter(item => item.code !== code)
  }

  function handleClearCompare() {
    compareFunds.value = []
  }

  function handleAddToCompare(fund: Fund) {
    if (compareFunds.value.some(item => item.code === fund.code)) {
      handleRemoveFromCompare(fund.code)
    } else if (compareFunds.value.length >= 5) {
      window.alert('最多只能对比5只基金')
    } else {
      compareFunds.value.push({ code: fund.code, name: fund.name })
    }
  }

  function toggleCompareMode() {
    if (router.currentRoute.value.name === 'compare') {
      handleClearCompare()
      watchlistDrawerOpen.value = false
      return router.push({ name: 'dashboard' })
    }
    return router.push({ name: 'compare' })
  }

  function handleSidebarCompare() {
    watchlistDrawerOpen.value = router.currentRoute.value.name !== 'compare'
    return toggleCompareMode()
  }

  return { compareFunds, watchlistDrawerOpen, openFund, handleRemoveFromCompare, handleClearCompare,
    handleAddToCompare, toggleCompareMode, handleSidebarCompare }
})
