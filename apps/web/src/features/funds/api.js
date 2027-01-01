import api from '../../shared/api/client'

export const fundAPI = {
  comparePeers(codes, { period, validate, disclosures, signal } = {}) {
    return api.get('/fund/comparison', {
      params: { codes: codes.join(','), period, disclosures: disclosures ? 1 : undefined, validate: validate ? 1 : undefined }, signal
    })
  },

  getRankings(params, signal) {
    return api.get("/fund/rankings", { params, signal })
  },

  // 搜索基金
  searchFunds(keyword, signal) {
    return api.get(`/fund/search?q=${encodeURIComponent(keyword)}`, { signal })
  },

  // 获取搜索数据库状态
  getSearchStatus() {
    return api.get('/fund/search/status')
  },

  // 更新搜索数据库
  updateSearchDatabase() {
    return api.post('/fund/search/update')
  },

  getHoldings(code, date, signal) {
    return api.get(`/fund/${code}/holdings`, { params: { report_date: date }, signal })
  },

  getFundQuote(code, signal) {
    return api.get(`/fund/${code}/quote`, { signal })
  },

  getNavHistory(code) {
    return api.get(`/fund/${code}/nav-history`)
  },

  getFundDetail(fundCode) {
    return api.get(`/fund/${fundCode}`)
  },

  // 获取基金对比数据（带缓存，包含风险指标）
  getFundCompareData(fundCode, forceRefresh = false) {
    const params = forceRefresh ? '?refresh=true' : ''
    return api.get(`/fund/${fundCode}/compare-data${params}`)
  }
}
