import { ref, onUnmounted } from 'vue'
import { fundAPI } from '../../../funds/api'

export function useFundSearch(storage, funds, activeTab, refreshing, fundOrder, fetchFundData) {
  const searchTerm = ref('')
  const searchResults = ref([])
  const selectedFunds = ref([])
  const addFundModalOpen = ref(false)
  const searchTimeoutRef = ref(null)
  const searchLoading = ref(false)
  const isSelected = (code) => selectedFunds.value.some(f => f.CODE === code)

  const openAddFundModal = () => {
    addFundModalOpen.value = true
    searchTerm.value = ''
    searchResults.value = []
    selectedFunds.value = []
  }

  const closeAddFundModal = () => {
    sequence++
    clearTimeout(searchTimeoutRef.value)
    searchLoading.value = false
    addFundModalOpen.value = false
    searchTerm.value = ''
    searchResults.value = []
    selectedFunds.value = []
  }

  const selectFundForAdd = (fund) => {
    selectedFunds.value = [fund]
  }
  // 搜索基金
  let sequence = 0
  const performSearch = async () => {
    const ticket = ++sequence
    const keyword = String(searchTerm.value || '').trim()
    if (!keyword) {
      searchResults.value = []
      return
    }
    try {
      searchLoading.value = true
      const res = await fundAPI.searchFunds(keyword)
      if (ticket !== sequence) return
      const payload = res?.data?.data
      const list = Array.isArray(payload) ? payload : (payload?.funds || [])
      searchResults.value = list.map(item => ({
        CODE: item.fund_code || item.CODE || item.code,
        NAME: item.fund_name || item.NAME || item.name
      })).filter(item => item.CODE && item.NAME)

      // 与顶部搜索一致：输入6位代码时，优先命中精确项并自动选择
      if (/^\d{6}$/.test(keyword)) {
        const exact = searchResults.value.find(item => item.CODE === keyword)
        if (exact) {
          selectedFunds.value = [exact]
        }
      }
    } catch (e) {
      if (ticket !== sequence) return
      console.error('搜索失败', e)
      searchResults.value = []
    } finally {
      if (ticket === sequence) searchLoading.value = false
    }
  }

  const handleSearchInput = () => {
    sequence++
    selectedFunds.value = []
    searchResults.value = []
    searchLoading.value = false
    if (searchTimeoutRef.value) clearTimeout(searchTimeoutRef.value)
    if (!String(searchTerm.value || '').trim()) {
      searchResults.value = []
      return
    }
    searchTimeoutRef.value = setTimeout(() => performSearch(), 150)
  }
  const pickSearchCandidate = () => {
    const keyword = String(searchTerm.value || '').trim()
    if (selectedFunds.value[0]) return selectedFunds.value[0]
    if (/^\d{6}$/.test(keyword)) {
      const exact = searchResults.value.find(item => item.CODE === keyword)
      if (exact) return exact
    }
    return searchResults.value.length === 1 ? searchResults.value[0] : null
  }

  const confirmAddFund = async () => {
    if (!selectedFunds.value.length && String(searchTerm.value || '').trim()) {
      await performSearch()
    }

    const fund = pickSearchCandidate()
    if (!fund?.CODE) return

    activeTab.value = 'all'
    if (funds.value.some(existing => existing.code === fund.CODE)) {
      closeAddFundModal()
      return
    }

    refreshing.value = true
    try {
      const data = await fetchFundData(fund.CODE, fund.NAME)
      const updated = [...funds.value, data]
      funds.value = updated
      storage.setItem('realtime_funds', JSON.stringify(updated))
      fundOrder.value = [...fundOrder.value.filter(c => c !== fund.CODE), fund.CODE]
      storage.setItem('realtime_fund_order', JSON.stringify(fundOrder.value))
      closeAddFundModal()
    } catch (e) {
      console.error(`添加基金 ${fund.CODE} 失败`, e)
    } finally {
      refreshing.value = false
    }
  }

  onUnmounted(closeAddFundModal)

  return {
    searchTerm, searchResults, selectedFunds, searchLoading, addFundModalOpen,
    openAddFundModal, closeAddFundModal, isSelected, selectFundForAdd, handleSearchInput, confirmAddFund
  }
}
