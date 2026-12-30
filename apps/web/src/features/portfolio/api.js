import { fundAPI } from '../funds/api'
import api from '../../shared/api/client'

export const ledgerAPI = {
  transactions: id => api.get('/ledgers/' + id + '/transactions'),
  write: (id, payload) => api.post('/ledgers/' + id + '/transactions', payload),
  performance: (id, params, signal) => api.get('/ledgers/' + id + '/performance', { params, signal, timeout: 180000 }),
  list: () => api.get('/ledgers'),
  save: book => api.post('/ledgers', book),
  analyze: (id, penetrate, signal) => api.get('/ledgers/' + id, {
    params: { penetrate: Number(penetrate) }, signal, timeout: 60000
  })
}

export async function loadFundQuote(code) {
  try {
    return (await fundAPI.getFundCompareData(code, true)).data
  } catch {
    try {
      return (await fundAPI.getFundDetail(code)).data
    } catch {
      return (await fundAPI.getFundCompareData(code)).data
    }
  }
}

export const stockQuote = code => api.get('/stock/' + code + '/quote', { timeout: 30000 })
