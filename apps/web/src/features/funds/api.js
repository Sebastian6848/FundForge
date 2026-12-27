import api from '../../shared/api/client'

export const fundAPI = {
  getHoldings(code, reportDate) {
    return api.get(`/fund/${code}/holdings`, { params: { report_date: reportDate } })
  },

  getRankings(params, signal) {
    return api.get("/fund/rankings", { params, signal })
  },

  // 搜索基金
  searchFunds(keyword) {
    return api.get(`/fund/search?q=${encodeURIComponent(keyword)}`)
  },

  // 获取搜索数据库状态
  getSearchStatus() {
    return api.get('/fund/search/status')
  },

  // 更新搜索数据库
  updateSearchDatabase() {
    return api.post('/fund/search/update')
  },

  // 获取基金详细信息
  getFundDetail(fundCode) {
    return api.get(`/fund/${fundCode}`)
  },

  // 获取基金对比数据（带缓存，包含风险指标）
  getFundCompareData(fundCode, forceRefresh = false) {
    const params = forceRefresh ? '?refresh=true' : ''
    return api.get(`/fund/${fundCode}/compare-data${params}`)
  }
}
