import api from '../../shared/api/client'

export const marketAPI = {
  sessions: () => api.get('/market/sessions'),
  world: region => api.get('/market/world', { params: { region } }),
  heatmap: (market, signal) => api.get('/market/heatmap', { params: { market }, signal }),
  trends: group => api.get('/market/trends', { params: { group } }),
  worldNews: () => api.get('/market/world-news'),
  metals: () => api.get('/market/gold/realtime'),
  volume: () => api.get('/market/volume'),

  // 获取市场概览（汇总数据）
  getOverview() {
    return api.get('/market/overview')
  },

  // 获取7x24快讯
  getFlashNews(count = 30, page = 1) {
    return api.get(`/market/news?count=${count}&page=${page}`)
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
