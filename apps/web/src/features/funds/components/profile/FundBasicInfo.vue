<template>
  <section v-if="fundInfo" class="fund-hero">
    <!-- 第一层级：身份信息、静态标签、核心净值与涨跌 -->
    <div class="hero-main">
      <div class="hero-identity">
        <div class="title-row">
          <h2 class="fund-title">{{ fundInfo.name || '未知基金' }}</h2>
          <button
            type="button"
            class="watchlist-btn"
            :class="{ 'is-saved': isInWatchlist }"
            @click="toggleWatchlist"
            :disabled="watchlistLoading"
            :title="isInWatchlist ? '移除自选' : '添加自选'"
          >
            <svg viewBox="0 0 24 24" width="13" height="13" :fill="isInWatchlist ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
            </svg>
            <span>{{ isInWatchlist ? '已自选' : '加自选' }}</span>
          </button>
        </div>

        <div class="tag-row">
          <span class="meta-tag code tabular-nums">{{ fundCode }}</span>
          <span v-if="fundInfo.fund_type" class="meta-tag">{{ fundInfo.fund_type }}</span>
          <span v-if="fundIndustryTag" class="meta-tag" :title="industryTagTitle">
            {{ fundIndustryTag.name }}
          </span>
          <span v-if="hasFee" class="meta-tag tabular-nums">
            费率 {{ formatRate(fundInfo.fund_rate) }}
          </span>
          <span v-if="hasMinSub" class="meta-tag tabular-nums">
            {{ formatMinSubscription(fundInfo.fund_minsg) }}起购
          </span>
        </div>
      </div>

      <div class="hero-quotes">
        <div class="quote-item is-primary">
          <span class="quote-label">
            {{ isEstimateFresh ? '盘中估算涨跌' : '日涨跌幅' }}
          </span>
          <span class="quote-val hero-lg tabular-nums" :class="getChangeClass(isEstimateFresh ? fundInfo.gszzl : fundInfo.actualChange)">
            {{ displayChange }}
          </span>
          <span v-if="!isEstimateFresh && fundInfo.jzrq" class="quote-sub tabular-nums">{{ fundInfo.jzrq }}</span>
        </div>

        <span class="quote-sep"></span>

        <div class="quote-item">
          <span class="quote-label">单位净值</span>
          <span class="quote-val tabular-nums">{{ fundInfo.dwjz || '--' }}</span>
          <span class="quote-sub tabular-nums">{{ fundInfo.jzrq || '--' }}</span>
        </div>

        <template v-if="isEstimateFresh">
          <span class="quote-sep"></span>
          <div class="quote-item">
            <span class="quote-label">估算净值</span>
            <span class="quote-val tabular-nums" :class="getChangeClass(fundInfo.gszzl)">
              {{ fundInfo.gsz || '--' }}
            </span>
            <span class="quote-sub tabular-nums">{{ fundInfo.gztime || '--' }}</span>
          </div>
        </template>
      </div>
    </div>

    <!-- 第二层级：4 等分核心收益率条 + 风险微指标 -->
    <div class="hero-footer">
      <div class="perf-strip">
        <div v-for="item in returnMetrics" :key="item.label" class="perf-cell">
          <span class="perf-label">{{ item.label }}</span>
          <span class="perf-value tabular-nums" :class="getChangeClass(item.value)">
            {{ formatReturn(item.value) }}
          </span>
        </div>
      </div>

      <div v-if="riskMetrics" class="risk-strip">
        <div class="risk-item">
          <span class="risk-label">夏普比率 (1年)</span>
          <span class="risk-val tabular-nums" :class="getSharpeClass(riskMetrics.sharpe_ratio_1y)">
            {{ riskMetrics.sharpe_ratio_1y ?? '--' }}
          </span>
        </div>
        <span class="risk-sep"></span>
        <div class="risk-item">
          <span class="risk-label">最大回撤 (1年)</span>
          <span class="risk-val tabular-nums negative">
            {{ riskMetrics.max_drawdown_1y != null ? -riskMetrics.max_drawdown_1y + '%' : '--' }}
          </span>
        </div>
        <span class="risk-sep"></span>
        <div class="risk-item">
          <span class="risk-label">年化波动率 (1年)</span>
          <span class="risk-val tabular-nums">
            {{ riskMetrics.volatility_1y != null ? riskMetrics.volatility_1y + '%' : '--' }}
          </span>
        </div>
        <div class="risk-item">
          <span class="risk-label">下行波动率 (1年)</span>
          <span class="risk-val tabular-nums">{{ riskMetrics.downside_deviation_1y != null ? riskMetrics.downside_deviation_1y + '%' : '--' }}</span>
        </div>
        <div class="risk-item">
          <span class="risk-label">索提诺比率 (1年)</span>
          <span class="risk-val tabular-nums">{{ riskMetrics.sortino_ratio_1y ?? '--' }}</span>
        </div>
        <small v-if="riskMetrics.methodology" class="risk-note">
          {{ riskMetrics.methodology.basis === 'reinvest' ? '已计入匹配除息日的现金分红' : '单位净值，未复权' }}
          · 年化按 {{ riskMetrics.methodology.periods_per_year }} 期
          <strong v-if="riskMetrics.methodology.extreme_dates?.length"> · 存在超过 50% 的单期变动</strong>
        </small>
      </div>
    </div>

    <div v-if="loading" class="loading">加载中…</div>
  </section>
</template>

<script>
import { useWatchlist } from '../../../watchlist/store'
import { fundAPI } from '../../api'
import { watchlistAPI } from '../../../watchlist/api'

export default {
  name: 'FundBasicInfo',
  props: {
    fundCode: {
      type: String,
      required: true
    },
    fundData: {
      type: Object,
      default: null
    },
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
    isEstimateFresh() {
      if (!this.fundInfo) return false
      const estimate = parseFloat(this.fundInfo.gsz)
      if (isNaN(estimate) || estimate <= 0) return false
      if (!this.fundInfo.gztime || !this.fundInfo.jzrq) return false
      const extractNorm = (v) => {
        const s = String(v)
        const m = s.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
        return m ? `${m[1]}-${String(m[2]).padStart(2, '0')}-${String(m[3]).padStart(2, '0')}` : ''
      }
      const estDate = extractNorm(this.fundInfo.gztime)
      const navDate = extractNorm(this.fundInfo.jzrq)
      return !!estDate && !!navDate && estDate > navDate
    },
    displayChange() {
      const value = this.isEstimateFresh ? this.fundInfo.gszzl : this.fundInfo.actualChange
      if (value === null || value === undefined || value === '') return '--'
      const num = parseFloat(value)
      if (isNaN(num)) return '--'
      return (num > 0 ? '+' : '') + num.toFixed(2) + '%'
    },
    returnMetrics() {
      if (!this.fundInfo) return []
      return [
        { label: '近1月', value: this.fundInfo.syl_1y },
        { label: '近3月', value: this.fundInfo.syl_3y },
        { label: '近6月', value: this.fundInfo.syl_6y },
        { label: '近1年', value: this.fundInfo.syl_1n }
      ]
    },
    hasFee() {
      const v = this.fundInfo?.fund_rate
      return v !== null && v !== undefined && v !== '' && !isNaN(parseFloat(v))
    },
    hasMinSub() {
      const v = this.fundInfo?.fund_minsg
      return v !== null && v !== undefined && v !== ''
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
      if (tag.basis === 'mixed') return basisMap.mixed
      const evidence = tag.ratio > 0
        ? `重仓占比 ${tag.ratio}% / 重仓股 ${tag.count || 0} 只`
        : `重仓股 ${tag.count || 0} 只`
      return `${basisMap[tag.basis] || '按基金信息识别'}：${tag.name}（${evidence}）`
    }
  },
  watch: {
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
        if (newCode && !this.fundData) {
          this.fetchFundInfo()
        }
        if (newCode) {
          this.checkWatchlistStatus()
        }
      }
    }
  },
  methods: {
    async checkWatchlistStatus() {
      try {
        const response = await watchlistAPI.checkInWatchlist(this.fundCode)
        this.isInWatchlist = response.data.in_watchlist
      } catch (error) {
        console.error('检查自选状态失败:', error)
        this.isInWatchlist = false
      }
    },

    async toggleWatchlist() {
      if (this.watchlistLoading || !this.fundCode) return

      this.watchlistLoading = true
      try {
        if (this.isInWatchlist) {
          await watchlistAPI.removeFromWatchlist(this.fundCode)
          this.isInWatchlist = false
        } else {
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
        }
        useWatchlist().loadWatchlist()
      } catch (error) {
        console.error('操作自选失败:', error)
        if (error.response?.status === 409) {
          this.isInWatchlist = true
        }
      } finally {
        this.watchlistLoading = false
      }
    },

    processFundData(data) {
      const realtime = data.realtime_estimate || {}
      let actualChange = null
      const trend = data.net_worth_trend || []
      if (trend.length >= 2) {
        const latest = parseFloat(trend[trend.length - 1]?.net_worth)
        const previous = parseFloat(trend[trend.length - 2]?.net_worth)
        if (latest > 0 && previous > 0) {
          actualChange = ((latest - previous) / previous) * 100
        }
      }

      const extractDate = (value) => {
        const s = String(value || '')
        const matched = s.match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
        return matched
          ? `${matched[1]}-${String(matched[2]).padStart(2, '0')}-${String(matched[3]).padStart(2, '0')}`
          : ''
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
        estimateChange = ((estimateNav - officialNav) / officialNav) * 100
      }

      this.fundInfo = {
        ...data,
        ...data.basic_info,
        name: data.basic_info?.fund_name || realtime.name,
        fund_rate: data.basic_info?.current_rate,
        fund_minsg: data.basic_info?.min_subscription_amount,
        syl_1y: data.performance?.['1_month_return'],
        syl_3y: data.performance?.['3_month_return'],
        syl_6y: data.performance?.['6_month_return'],
        syl_1n: data.performance?.['1_year_return'],
        dwjz: officialNavValue,
        jzrq: officialNavDate,
        gsz: realtime.estimate_value,
        gszzl: estimateChange,
        gztime: realtime.estimate_time,
        actualChange
      }
    },

    async fetchFundInfo() {
      this.loading = true
      try {
        const response = await fundAPI.getFundDetail(this.fundCode)
        this.processFundData(response.data)
      } catch (error) {
        console.error('获取基金信息失败:', error)
        this.fundInfo = null
      } finally {
        this.loading = false
      }
    },

    getChangeClass(value) {
      if (value === null || value === undefined || value === '') return ''
      const num = parseFloat(value)
      if (isNaN(num)) return ''
      return num > 0 ? 'positive' : num < 0 ? 'negative' : ''
    },

    getSharpeClass(value) {
      if (value === null || value === undefined || value === '') return ''
      const num = parseFloat(value)
      if (isNaN(num)) return ''
      if (num >= 1) return 'positive'
      if (num < 0) return 'negative'
      return ''
    },

    formatReturn(value) {
      if (value === null || value === undefined || value === '') return '--'
      const num = parseFloat(value)
      if (isNaN(num)) return '--'
      return (num > 0 ? '+' : '') + num.toFixed(2) + '%'
    },

    formatRate(value) {
      if (value === null || value === undefined || value === '') return '--'
      const num = parseFloat(value)
      return isNaN(num) ? '--' : num + '%'
    },

    formatMinSubscription(value) {
      if (value === null || value === undefined || value === '') return '--'
      return value + '元'
    }
  }
}
</script>

<style scoped>
.fund-hero {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  margin-bottom: 16px;
  overflow: hidden;
}

.hero-main {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  padding: 20px 22px 18px;
  flex-wrap: wrap;
}

.hero-identity {
  flex: 1;
  min-width: 260px;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.fund-title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.4px;
  line-height: 1.25;
  color: var(--text-primary);
}

.watchlist-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 9px;
  border: 1px solid var(--border-default);
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}

.watchlist-btn:hover:not(:disabled) {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.watchlist-btn.is-saved {
  background: var(--warning-soft);
  border-color: var(--warning-border);
  color: var(--warning);
  font-weight: 600;
}

.tag-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.meta-tag {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--radius-sm);
  background: var(--bg-muted);
  color: var(--text-secondary);
  font-size: 11.5px;
  font-weight: 500;
}

.meta-tag.code {
  color: var(--accent);
  background: var(--accent-soft);
  font-weight: 600;
}

.hero-quotes {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-shrink: 0;
}

.quote-item {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  min-width: 84px;
}

.quote-label {
  font-size: 11.5px;
  color: var(--text-tertiary);
  font-weight: 500;
}

.quote-val {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--text-primary);
  letter-spacing: -0.4px;
}

.quote-val.hero-lg {
  font-size: 28px;
  letter-spacing: -0.6px;
}

.quote-sub {
  font-size: 11px;
  color: var(--text-tertiary);
}

.quote-sep {
  width: 1px;
  height: 36px;
  background: var(--border-subtle);
}

/* 第二层级：4 等分收益率条 + 风险微指标 */
.hero-footer {
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  border-top: 1px solid var(--border-subtle);
  background: var(--bg-subtle);
  flex-wrap: wrap;
}

.perf-strip {
  flex: 1;
  min-width: 340px;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.perf-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  gap: 2px;
  padding: 12px 22px;
  position: relative;
}

.perf-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  right: 0;
  top: 24%;
  height: 52%;
  width: 1px;
  background: var(--border-default);
}

.perf-label {
  font-size: 11.5px;
  color: var(--text-tertiary);
  font-weight: 500;
}

.perf-value {
  font-size: 19px;
  font-weight: 700;
  line-height: 1.25;
  color: var(--text-primary);
  letter-spacing: -0.3px;
}

.risk-note {
  flex-basis: 100%;
  color: var(--text-tertiary);
  font-size: 11px;
}

.risk-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
  padding: 12px 22px;
  border-left: 1px solid var(--border-default);
}

.risk-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.risk-label {
  font-size: 11px;
  color: var(--text-tertiary);
  white-space: nowrap;
}

.risk-val {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.risk-sep {
  width: 1px;
  height: 24px;
  background: var(--border-default);
}

.positive { color: var(--up) !important; }
.negative { color: var(--down) !important; }

.loading {
  text-align: center;
  padding: 12px;
  color: var(--text-tertiary);
  font-size: 12.5px;
}

@media (max-width: 1024px) {
  .risk-strip {
    width: 100%;
    border-left: none;
    border-top: 1px solid var(--border-default);
  }
}

@media (max-width: 680px) {
  .hero-main {
    padding: 16px;
  }
  .hero-quotes {
    width: 100%;
    justify-content: space-between;
  }
  .quote-item {
    align-items: flex-start;
  }
  .perf-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .perf-cell:nth-child(2)::after {
    display: none;
  }
  .perf-cell:nth-child(-n + 2) {
    border-bottom: 1px solid var(--border-default);
  }
}
</style>
