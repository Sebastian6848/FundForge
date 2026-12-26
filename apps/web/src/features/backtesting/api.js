import api from '../../shared/api/client'

export const backtestAPI = {
  // 定投回测
  runStrategy(data) {
    return api.post('/backtest/strategy', data)
  }
}
