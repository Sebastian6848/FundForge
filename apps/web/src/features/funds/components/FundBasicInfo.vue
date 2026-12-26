<template>
  <div v-if="fundInfo" class="fund-hero">
    <div class="hero-top">
      <div class="hero-identity">
        <div class="eyebrow-row">
          <span class="fund-code">{{ fundCode }}</span>
          <span
            v-if="fundIndustryTag"
            class="industry-tag"
            :title="industryTagTitle"
          >
            {{ fundIndustryTag.name }}
          </span>
          <button
            class="watchlist-btn"
            :class="{ 'in-watchlist': isInWatchlist }"
            @click="toggleWatchlist"
            :disabled="watchlistLoading"
            :title="isInWatchlist ? '移除自选' : '添加自选'"
          >
            <span class="star-icon">{{ isInWatchlist ? '★' : '☆' }}</span>
            <span>{{ isInWatchlist ? '已自选' : '加自选' }}</span>
          </button>
        </div>

        <h2 class="fund-title">{{ fundInfo.name || '未知基金' }}</h2>

        <div v-if="riskMetrics" class="hero-risk-row">
          <div class="risk-stat">
            <span class="risk-label">夏普比率 (1年)</span>
            <span class="risk-val" :class="getSharpeClass(riskMetrics.sharpe_ratio_1y)">
              {{ riskMetrics.sharpe_ratio_1y ?? '--' }}
            </span>
          </div>
          <span class="v-divider"></span>
          <div class="risk-stat">
            <span class="risk-label">最大回撤 (1年)</span>
            <span class="risk-val negative">
              {{ riskMetrics.max_drawdown_1y != null ? -riskMetrics.max_drawdown_1y + '%' : '--' }}
            </span>
          </div>
          <span class="v-divider"></span>
          <div class="risk-stat">
            <span class="risk-label">年化波动率</span>
            <span class="risk-val">
              {{ riskMetrics.volatility_1y != null ? riskMetrics.volatility_1y + '%' : '--' }}
            </span>
          </div>
        </div>
      </div>

      <div class="hero-numbers">
        <div class="hero-kpi-group">
          <div class="kpi-block primary">
            <div class="kpi-label">
              <span class="kpi-dot" :class="getChangeClass(isEstimateFresh ? fundInfo.gszzl : fundInfo.actualChange)"></span>
              {{ isEstimateFresh ? '盘中估算涨跌' : '日涨跌幅' }}
            </div>
            <div class="kpi-value hero-lg" :class="getChangeClass(isEstimateFresh ? fundInfo.gszzl : fundInfo.actualChange)">
              {{ displayChange }}
            </div>
            <div v-if="!isEstimateFresh && fundInfo.jzrq" class="kpi-date">{{ formatDate(fundInfo.jzrq) }}</div>
          </div>

          <span class="kpi-sep"></span>

          <div class="kpi-block">
            <div class="kpi-label">单位净值{{ isEstimateFresh ? ' (最新)' : '' }}</div>
            <div class="kpi-value">{{ fundInfo.dwjz || '--' }}</div>
            <div class="kpi-date">{{ formatDate(fundInfo.jzrq) }}</div>
          </div>

          <template v-if="isEstimateFresh">
            <span class="kpi-sep"></span>
            <div class="kpi-block">
              <div class="kpi-label">估算净值</div>
              <div class="kpi-value" :class="getChangeClass(fundInfo.gszzl)">
                {{ fundInfo.gsz || '--' }}
              </div>
              <div class="kpi-date">{{ formatTime(fundInfo.gztime) }}</div>
            </div>
          </template>
        </div>
      </div>
    </div>

    <div class="perf-strip">
      <div class="perf-cell">
        <span class="perf-label">近1月</span>
        <span class="perf-value" :class="getChangeClass(fundInfo.syl_1y)">
          {{ fundInfo.syl_1y ? (fundInfo.syl_1y > 0 ? '+' : '') + fundInfo.syl_1y + '%' : '--' }}
        </span>
      </div>
      <div class="perf-cell">
        <span class="perf-label">近3月</span>
        <span class="perf-value" :class="getChangeClass(fundInfo.syl_3y)">
          {{ fundInfo.syl_3y ? (fundInfo.syl_3y > 0 ? '+' : '') + fundInfo.syl_3y + '%' : '--' }}
        </span>
      </div>
      <div class="perf-cell">
        <span class="perf-label">近6月</span>
        <span class="perf-value" :class="getChangeClass(fundInfo.syl_6y)">
          {{ fundInfo.syl_6y ? (fundInfo.syl_6y > 0 ? '+' : '') + fundInfo.syl_6y + '%' : '--' }}
        </span>
      </div>
      <div class="perf-cell">
        <span class="perf-label">近1年</span>
        <span class="perf-value" :class="getChangeClass(fundInfo.syl_1n)">
          {{ fundInfo.syl_1n ? (fundInfo.syl_1n > 0 ? '+' : '') + fundInfo.syl_1n + '%' : '--' }}
        </span>
      </div>
      <div class="perf-cell">
        <span class="perf-label">现费率</span>
        <span class="perf-value neutral">{{ formatRate(fundInfo.fund_rate) }}</span>
      </div>
      <div class="perf-cell">
        <span class="perf-label">最小申购</span>
        <span class="perf-value neutral">{{ formatMinSubscription(fundInfo.fund_minsg) }}</span>
      </div>
    </div>

    <div v-if="loading" class="loading">加载中...</div>
  </div>
</template>

<script>
import { fundAPI } from '../api'
import { watchlistAPI } from '../../watchlist/api'

export default {
  name: 'FundBasicInfo',
  props: {
    fundCode: {
      type: String,
      required: true
    },
    // 新增：接收父组件传递的基金数据，避免重复请求
    fundData: {
      type: Object,
      default: null
    },
    // 新增：接收风险指标
    riskMetrics: {
      type: Object,
      default: null
    }
  },
  data() {
    return {
      fundInfo: null,
      loading: false,
      isInWatchlist: false,
      watchlistLoading: false
    }
  },
  computed: {
    // 判断盘中估值是否比已公布净值更新（盘中且净值未更新）
    isEstimateFresh() {
      if (!this.fundInfo) return false
      const estimate = parseFloat(this.fundInfo.gsz)
      if (isNaN(estimate) || estimate <= 0) return false
      if (!this.fundInfo.gztime || !this.fundInfo.jzrq) return false
      // 比较日期部分：估值日期 > 净值日期 → 盘中估值更新鲜
      // 使用正则提取并规范化日期，避免 "2026-6-23" vs "2026-06-21" 零填充比较错误
      const extractNorm = (v) => {
        const s = String(v)
        const m = s.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
        return m ? `${m[1]}-${String(m[2]).padStart(2, '0')}-${String(m[3]).padStart(2, '0')}` : ''
      }
      const estDate = extractNorm(this.fundInfo.gztime)
      const navDate = extractNorm(this.fundInfo.jzrq)
      return !!estDate && !!navDate && estDate > navDate
    },
    // 显示涨跌幅（盘中用估算涨跌，净值更新后显示实际涨跌）
    displayChange() {
      const value = this.isEstimateFresh ? this.fundInfo.gszzl : this.fundInfo.actualChange
      if (value === null || value === undefined || value === '') return '--'
      const num = parseFloat(value)
      if (isNaN(num)) return '--'
      return (num > 0 ? '+' : '') + num.toFixed(2) + '%'
    },
    fundIndustryTag() {
      return this.fundInfo?.fund_industry_tag || this.fundInfo?.portfolio?.industry_tag || null
    },
    industryTagTitle() {
      const tag = this.fundIndustryTag
      if (!tag) return ''
      const basisMap = {
        fund_type: '按基金类型识别',
        fund_name_topic: '按基金名称主题识别',
        broad_index_name: '按宽基指数名称识别',
        index_topic: '按指数或ETF主题识别',
        holding_count: '按重仓股行业数量识别',
        holding_weight: '按重仓股行业权重识别',
        market_region: '按投资市场识别',
        mixed: '未识别到明确行业或市场主题'
      }
      if (tag.basis === 'mixed') {
        return basisMap.mixed
      }
      const evidence = tag.ratio > 0
        ? `重仓占比 ${tag.ratio}% / 重仓股 ${tag.count || 0} 只`
        : `重仓股 ${tag.count || 0} 只`
      return `${basisMap[tag.basis] || '按基金信息识别'}：${tag.name}（${evidence}）`
    }
  },
  watch: {
    // 监听父组件传递的数据
    fundData: {
      immediate: true,
      handler(newData) {
        if (newData) {
          this.processFundData(newData)
        }
      }
    },
    fundCode: {
      immediate: true,
      handler(newCode) {
        // 只有在没有父组件传递数据时才自己请求
        if (newCode && !this.fundData) {
          this.fetchFundInfo()
        }
        // 检查自选状态
        if (newCode) {
          this.checkWatchlistStatus()
        }
      }
    }
  },
  methods: {
    // 检查是否在自选列表中
    async checkWatchlistStatus() {
      try {
        const response = await watchlistAPI.checkInWatchlist(this.fundCode)
        this.isInWatchlist = response.data.in_watchlist
      } catch (error) {
        console.error('检查自选状态失败:', error)
        this.isInWatchlist = false
      }
    },
    
    // 切换自选状态
    async toggleWatchlist() {
      if (this.watchlistLoading || !this.fundCode) return
      
      this.watchlistLoading = true
      try {
        if (this.isInWatchlist) {
          // 移除自选
          await watchlistAPI.removeFromWatchlist(this.fundCode)
          this.isInWatchlist = false
          window.dispatchEvent(new CustomEvent('watchlist-updated', {
            detail: { fundCode: this.fundCode, action: 'remove' }
          }))
        } else {
          // 添加自选
          const fundName = this.fundInfo?.name || this.fundInfo?.fund_name || this.fundCode
          const fundType = this.fundInfo?.fund_type || ''
          await watchlistAPI.addToWatchlist(this.fundCode, fundName, fundType, null, {
            name: fundName,
            net_worth: this.fundInfo?.dwjz,
            net_worth_date: this.fundInfo?.jzrq,
            estimate_value: this.fundInfo?.gsz,
            estimate_change: this.fundInfo?.gszzl,
            estimate_time: this.fundInfo?.gztime
          })
          this.isInWatchlist = true
          window.dispatchEvent(new CustomEvent('watchlist-updated', {
            detail: { fundCode: this.fundCode, action: 'add' }
          }))
        }
      } catch (error) {
        console.error('操作自选失败:', error)
        // 如果是已存在的错误，说明实际上已经在自选中了
        if (error.response?.status === 409) {
          this.isInWatchlist = true
        }
      } finally {
        this.watchlistLoading = false
      }
    },
    
    // 处理基金数据（可来自父组件传递或自己请求）
    processFundData(data) {
      const realtime = data.realtime_estimate || {}

      // 从净值走势中计算实际日涨跌幅（对比最近两个净值）
      let actualChange = null
      const trend = data.net_worth_trend || []
      if (trend.length >= 2) {
        const latest = parseFloat(trend[trend.length - 1]?.net_worth)
        const previous = parseFloat(trend[trend.length - 2]?.net_worth)
        if (latest > 0 && previous > 0) {
          actualChange = ((latest - previous) / previous * 100)
        }
      }

      const extractDate = (value) => {
        const s = String(value || '')
        const matched = s.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
        if (matched) {
          return `${matched[1]}-${String(matched[2]).padStart(2, '0')}-${String(matched[3]).padStart(2, '0')}`
        }
        return ''
      }
      const estimateDate = extractDate(realtime.estimate_time)
      const trendLatest = Array.isArray(data.net_worth_trend) && data.net_worth_trend.length
        ? data.net_worth_trend[data.net_worth_trend.length - 1]
        : null
      const trendLatestDate = extractDate(trendLatest?.date)
      const realtimeNavDate = extractDate(realtime.net_worth_date)
      const useTrendOfficial = trendLatest
        && trendLatest.net_worth !== undefined
        && trendLatest.net_worth !== null
        && trendLatestDate
        && (!realtimeNavDate || trendLatestDate >= realtimeNavDate)
      const officialNavValue = useTrendOfficial ? trendLatest.net_worth : realtime.net_worth
      const officialNavDate = useTrendOfficial ? trendLatest.date : realtime.net_worth_date
      const navDate = extractDate(officialNavDate)
      const estimateNav = parseFloat(realtime.estimate_value)
      const officialNav = parseFloat(officialNavValue)
      let estimateChange = realtime.estimate_change
      if (estimateDate && navDate && estimateDate > navDate && estimateNav > 0 && officialNav > 0) {
        estimateChange = ((estimateNav - officialNav) / officialNav * 100)
      }

      this.fundInfo = {
        ...data,
        ...data.basic_info,
        // 映射新字段名到模板使用的字段名
        name: data.basic_info?.fund_name || realtime.name,
        fund_rate: data.basic_info?.current_rate,
        fund_Rate: data.basic_info?.current_rate,
        fund_minsg: data.basic_info?.min_subscription_amount,
        fund_min_subscription: data.basic_info?.min_subscription_amount,
        // 映射业绩数据（新格式使用下划线分隔）
        syl_1y: data.performance?.['1_month_return'],
        syl_3y: data.performance?.['3_month_return'],
        syl_6y: data.performance?.['6_month_return'],
        syl_1n: data.performance?.['1_year_return'],
        // 映射实时估值数据
        dwjz: officialNavValue,          // 单位净值
        jzrq: officialNavDate,     // 净值日期
        gsz: realtime.estimate_value,       // 估算净值
        gszzl: estimateChange,              // 估算涨跌幅
        gztime: realtime.estimate_time,     // 估值时间
        // 实际日涨跌幅（基于已公布净值计算）
        actualChange: actualChange
      }
    },
    async fetchFundInfo() {
      this.loading = true
      try {
        const response = await fundAPI.getFundDetail(this.fundCode)
        const data = response.data
        this.processFundData(data)
      } catch (error) {
        console.error('获取基金信息失败:', error)
        this.fundInfo = null
      } finally {
        this.loading = false
      }
    },
    getChangeClass(value) {
      if (!value) return ''
      const num = parseFloat(value)
      return num > 0 ? 'positive' : num < 0 ? 'negative' : ''
    },
    getSharpeClass(value) {
      if (!value) return ''
      const num = parseFloat(value)
      if (num >= 1) return 'positive'
      if (num >= 0) return ''
      return 'negative'
    },
    formatDate(dateStr) {
      if (!dateStr) return '--'
      return dateStr
    },
    formatTime(timeStr) {
      if (!timeStr) return '--'
      return timeStr
    },
    formatRate(value) {
      // 处理费率显示：null/undefined/空值显示 '--'，数字显示带百分号
      if (value === null || value === undefined || value === '') {
        return '--'
      }
      const num = parseFloat(value)
      if (isNaN(num)) {
        return '--'
      }
      return num + '%'
    },
    formatMinSubscription(value) {
      // 处理最小申购显示
      if (value === null || value === undefined || value === '') {
        return '--'
      }
      return value + '元'
    }
  }
}
</script>

<style scoped>
.fund-hero {
  background: var(--glass-bg-card);
  backdrop-filter: var(--glass-blur-lg);
  -webkit-backdrop-filter: var(--glass-blur-lg);
  border: 1px solid var(--glass-border);
  border-radius: 24px;
  padding: 26px 28px 22px;
  box-shadow: var(--shadow-glass);
  margin-bottom: 18px;
  color: var(--text-primary);
}

.hero-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 28px;
  flex-wrap: wrap;
}

.hero-identity {
  flex: 1;
  min-width: 280px;
}

.eyebrow-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.fund-code {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: var(--radius-pill);
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.3px;
}

.industry-tag {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: var(--radius-pill);
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
}

.watchlist-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 11px;
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.18s ease;
}

.watchlist-btn:hover:not(:disabled) {
  background: var(--glass-bg-hover);
  color: var(--text-primary);
  border-color: var(--glass-border-strong);
}

.watchlist-btn.in-watchlist {
  background: var(--warning-bg);
  border-color: var(--warning-border);
  color: var(--warning-color);
  font-weight: 600;
}

.star-icon { font-size: 13px; }

.fund-title {
  margin: 0 0 14px;
  font-size: 28px;
  font-weight: 750;
  letter-spacing: -0.6px;
  line-height: 1.2;
  color: var(--text-primary);
}

.hero-risk-row {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}

.risk-stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.risk-label {
  font-size: 11px;
  color: var(--text-tertiary);
  font-weight: 500;
}

.risk-val {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}

.v-divider {
  width: 1px;
  height: 26px;
  background: var(--glass-border-subtle);
}

.hero-numbers {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}

.hero-kpi-group {
  display: flex;
  align-items: center;
  gap: 22px;
  padding: 14px 22px;
  border-radius: 18px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
}

.kpi-block {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 96px;
}

.kpi-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--text-tertiary);
}

.kpi-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--flat-color);
}
.kpi-dot.positive { background: var(--up-color); }
.kpi-dot.negative { background: var(--down-color); }

.kpi-value {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.6px;
}

.kpi-value.hero-lg {
  font-size: 36px;
  letter-spacing: -1px;
}

.kpi-date {
  font-size: 11px;
  color: var(--text-tertiary);
  font-variant-numeric: tabular-nums;
}

.kpi-sep {
  width: 1px;
  height: 44px;
  background: var(--glass-border-subtle);
}

/* 统一中性磨砂玻璃业绩条（无花哨彩虹底色，涨跌数字一目了然） */
.perf-strip {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  margin-top: 22px;
  border-radius: 16px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  overflow: hidden;
}

.perf-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 13px 10px;
  position: relative;
  transition: background-color 0.18s ease;
}

.perf-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  right: 0;
  top: 22%;
  height: 56%;
  width: 1px;
  background: var(--glass-border-subtle);
}

.perf-cell:hover {
  background: var(--glass-bg-hover);
}

.perf-label {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--text-tertiary);
}

.perf-value {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.3px;
}

.perf-value.neutral {
  color: var(--text-primary);
}

.positive { color: var(--up-color) !important; }
.negative { color: var(--down-color) !important; }

.loading {
  text-align: center;
  padding: 16px;
  color: var(--text-tertiary);
  font-size: 13px;
}

@media (max-width: 960px) {
  .perf-strip {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .perf-cell:nth-child(3)::after { display: none; }
  .perf-cell:nth-child(-n+3) { border-bottom: 1px solid var(--glass-border-subtle); }
}

@media (max-width: 600px) {
  .fund-hero { padding: 18px 16px; }
  .fund-title { font-size: 22px; }
  .hero-kpi-group { width: 100%; justify-content: space-between; }
  .perf-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
