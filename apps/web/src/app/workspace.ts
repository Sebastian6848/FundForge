import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useRouter } from 'vue-router'

type Fund = { code: string; name: string; group: string; category: string }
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
    if (!fund.group || (compareFunds.value.length && compareFunds.value[0].group !== fund.group)) return
    if (compareFunds.value.some(item => item.code === fund.code)) {
      return
    } else if (compareFunds.value.length >= 5) {
      window.alert('最多只能对比5只基金')
    } else {
      compareFunds.value.push(fund)
    }
  }

  return { compareFunds, watchlistDrawerOpen, openFund, handleRemoveFromCompare, handleClearCompare,
    handleAddToCompare }
})
