import { ref } from 'vue'
import { defineStore } from 'pinia'
import { getDateText } from '../../shared/dates'
import { watchlistAPI } from './api'

export const useWatchlist = defineStore('watchlist', () => {
  const watchlist = ref([])
  const groups = ref([])
  const loading = ref(false)
  const expandedGroups = ref([null])
  const isInitialLoad = ref(true)
  const lastEstimateUpdate = ref(null)
  const isRefreshingEstimates = ref(false)
  // 加载数据
  let sequence = 0
  const loadWatchlist = async () => {
    const ticket = ++sequence
    loading.value = true
    try {
      const response = await watchlistAPI.getWatchlist()
      if (ticket !== sequence) return
      watchlist.value = response.data.data || []
      groups.value = response.data.groups || []
      // 仅首次加载时展开所有分组，后续刷新保持用户的折叠状态
      if (isInitialLoad.value) {
        expandedGroups.value = [null, ...groups.value.map(g => g.id)]
        isInitialLoad.value = false
      } else {
        // 移除已删除分组的展开状态，添加新分组到展开列表
        const validGroupIds = new Set([null, ...groups.value.map(g => g.id)])
        expandedGroups.value = expandedGroups.value.filter(id => validGroupIds.has(id))
      }
    } catch (error) {
      console.error('加载自选列表失败:', error)
    } finally {
      if (ticket === sequence) loading.value = false
    }
  }

  const refreshEstimates = async () => {
    if (isRefreshingEstimates.value || watchlist.value.length === 0) return

    isRefreshingEstimates.value = true
    try {
      const response = await watchlistAPI.refreshEstimates()
      // 先重新加载整个列表（后端 refresh-estimates 已提交最新估值到数据库）
      await loadWatchlist()
      // 再用 refresh-estimates 的直接返回值补充可能遗漏的字段
      if (response.data && response.data.data) {
        const estimateMap = {}
        response.data.data.forEach(item => {
          estimateMap[item.fund_code] = item
        })

        watchlist.value.forEach(fund => {
          const newEstimate = estimateMap[fund.fund_code]
          if (newEstimate) {
            // 只在数据库返回缺失时用直接返回值补全
            if (!fund.estimate_value && newEstimate.estimate_value) {
              fund.estimate_value = newEstimate.estimate_value
            }
            if (!fund.estimate_change && newEstimate.estimate_change) {
              fund.estimate_change = newEstimate.estimate_change
            }
            if (!fund.estimate_time && newEstimate.estimate_time) {
              fund.estimate_time = newEstimate.estimate_time
            }
            if (!fund.net_worth && newEstimate.net_worth) {
              fund.net_worth = newEstimate.net_worth
              fund.net_worth_date = newEstimate.net_worth_date
            } else if (newEstimate.net_worth_date && fund.net_worth_date && getDateText(newEstimate.net_worth_date) > getDateText(fund.net_worth_date)) {
              fund.net_worth = newEstimate.net_worth
              fund.net_worth_date = newEstimate.net_worth_date
            }
          }
        })
      }
      lastEstimateUpdate.value = new Date().toLocaleTimeString()
    } catch (error) {
      console.error('刷新估值失败:', error)
    } finally {
      isRefreshingEstimates.value = false
    }
  }

  return {
    watchlist, groups, loading, expandedGroups, lastEstimateUpdate, isRefreshingEstimates,
    loadWatchlist, refreshEstimates
  }
})
