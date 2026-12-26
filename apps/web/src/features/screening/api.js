import api from '../../shared/api/client'

export const screeningAPI = {
  // 获取筛选数据库状态
  getStatus() {
    return api.get('/screening/status')
  },

  // 获取更新进度（仅内存，极快）
  getProgress() {
    return api.get('/screening/progress')
  },

  // 启动数据更新（直接获取完整数据）
  startUpdate(options = {}) {
    return api.post('/screening/update', options)
  },

  // 停止更新
  stopUpdate() {
    return api.post('/screening/stop')
  },

  // 查询筛选基金
  query(params) {
    return api.post('/screening/query', params)
  },

  getIndustryTags() {
    return api.get('/screening/industry-tags')
  }
}
