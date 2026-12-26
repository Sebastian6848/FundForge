import api from '../../shared/api/client'

export const marketAPI = {
  // 获取市场概览（汇总数据）
  getOverview() {
    return api.get('/market/overview')
  },

  // 获取7x24快讯
  getFlashNews(count = 30, page = 1) {
    return api.get(`/market/news?count=${count}&page=${page}`)
  },

  // 获取行业板块排行
  getSectorRank(limit = 90) {
    return api.get(`/market/sectors?limit=${limit}`)
  },

  // 获取历史金价
  getGoldHistory(days = 10) {
    return api.get(`/market/gold/history?days=${days}`)
  },

  // 获取多指数分时数据
  getIndicesIntraday() {
    return api.get('/market/indices/intraday')
  },

  // 获取个股实时行情
  getStockQuote(code) {
    return api.get(`/stock/${code}/quote`)
  },

  // 获取个股历史K线数据
  getStockKline(code, params = {}) {
    return api.get(`/stock/${code}/kline`, { params })
  }
}
