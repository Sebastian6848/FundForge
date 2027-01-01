import api from '../../shared/api/client'

export const researchAPI = {
  getOverlap(category, period, signal) {
    return api.get('/research/ranking-overlap', { params: { category, period }, signal, timeout: 45000 })
  },

  getBoard(section, signal) {
    return api.get('/research/' + section, { params: { limit: section === 'etf-tracking' ? 80 : 20 }, signal, timeout: 45000 })
  }
}

export const getSeries = (group, code, signal) =>
  api.get('/research/series/' + group, { params: { code }, signal, timeout: 18000 })
