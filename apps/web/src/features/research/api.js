import api from '../../shared/api/client'

export const researchAPI = {
  getDashboard(params = {}) {
    return api.get('/research/dashboard', { params })
  },

  getIndustryPerformance() {
    return api.get('/research/industry-performance')
  },

  rebuildIndustryPerformance() {
    return api.post('/research/rebuild-industry-performance')
  }
}
