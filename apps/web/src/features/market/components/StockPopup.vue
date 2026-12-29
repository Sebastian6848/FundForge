<template>
  <div class="stock-popup">
    <!-- 加载状态 -->
    <div v-if="loading" class="stock-loading">
      <div class="loading-spinner"></div>
      <p>正在获取行情数据...</p>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="error" class="stock-error">
      <span class="error-icon">⚠️</span>
      <p>{{ error }}</p>
    </div>

    <!-- 行情数据 -->
    <div v-else-if="stockData" class="stock-content">
      <!-- 头部：名称 + 代码 -->
      <div class="stock-header">
        <div class="stock-title">
          <h2>{{ stockData.name }}</h2>
          <RouterLink class="ui-btn" :to="{ name: 'stock', params: { code: stockData.code } }">个股研究 ↗</RouterLink>
          <span class="stock-code">{{ stockData.code }}</span>
          <span v-if="stockData.exchange" class="stock-exchange">{{ exchangeLabel }} {{ stockData.currency }}</span>
        </div>
      </div>

      <!-- 核心行情：价格 + 涨跌 -->
      <div class="stock-price-section">
        <div class="current-price" :class="changeClass">
          {{ formatPrice(stockData.price) }}
        </div>
        <div class="price-change">
          <span class="change-value" :class="changeClass">
            {{ formatChange(stockData.change) }}
          </span>
          <span class="change-percent" :class="changeClass">
            {{ formatPercent(stockData.changePercent) }}
          </span>
        </div>
      </div>

      <!-- 行情详情网格 -->
      <div class="stock-detail-grid">
        <div class="detail-item">
          <span class="detail-label">今开</span>
          <span class="detail-value">{{ formatPrice(stockData.open) }}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">昨收</span>
          <span class="detail-value">{{ formatPrice(stockData.prevClose) }}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">最高</span>
          <span class="detail-value high">{{ formatPrice(stockData.high) }}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">最低</span>
          <span class="detail-value low">{{ formatPrice(stockData.low) }}</span>
        </div>
      </div>

      <!-- 交易数据 -->
      <div class="stock-section">
        <h4 class="section-title">交易数据</h4>
        <div class="stock-detail-grid">
          <div class="detail-item">
            <span class="detail-label">成交量</span>
            <span class="detail-value">{{ formatVolume(stockData.volume) }}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">成交额</span>
            <span class="detail-value">{{ formatAmount(stockData.amount) }}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">换手率</span>
            <span class="detail-value">{{ formatPercent(stockData.turnoverRate) }}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">振幅</span>
            <span class="detail-value">{{ formatPercent(stockData.amplitude) }}</span>
          </div>
        </div>
      </div>

      <!-- 估值数据 -->
      <div class="stock-section">
        <h4 class="section-title">估值指标</h4>
        <div class="stock-detail-grid">
          <div class="detail-item">
            <span class="detail-label">市盈率(动)</span>
            <span class="detail-value">{{ formatPE(stockData.pe) }}</span>
          </div>
          <div class="detail-item">
            <span class="detail-label">总市值</span>
            <span class="detail-value">{{ formatMarketCap(stockData.marketCap) }}</span>
          </div>
        </div>
      </div>

      <!-- 历史走势图 -->
      <div class="stock-section chart-section">
        <div class="chart-header">
          <h4 class="section-title">走势图</h4>
          <SegmentedControl
            v-model="klineSelectedRange"
            :items="klinePeriods"
            aria-label="K线时间范围"
            size="xs"
          />
        </div>
        <div class="chart-loading" v-if="klineLoading">
          <div class="loading-spinner"></div>
          <span>加载走势数据...</span>
        </div>
        <div class="chart-error" v-else-if="klineError">
          <span>{{ klineError }}</span>
        </div>
        <div class="chart-wrapper" v-else-if="filteredKlineData.length > 0">
          <div ref="klineChartEl" class="kline-chart"></div>
          <div class="chart-summary" v-if="klineSummary">
            <div class="summary-item">
              <span class="summary-label">区间涨幅</span>
              <span class="summary-value" :class="klineSummary.changePercent >= 0 ? 'up' : 'down'">
                {{ klineSummary.changePercent >= 0 ? '+' : '' }}{{ klineSummary.changePercent.toFixed(2) }}%
              </span>
            </div>
            <div class="summary-item">
              <span class="summary-label">起始价</span>
              <span class="summary-value">{{ klineSummary.startPrice.toFixed(2) }}</span>
            </div>
            <div class="summary-item">
              <span class="summary-label">最新价</span>
              <span class="summary-value">{{ klineSummary.endPrice.toFixed(2) }}</span>
            </div>
            <div class="summary-item">
              <span class="summary-label">最高</span>
              <span class="summary-value high">{{ klineSummary.high.toFixed(2) }}</span>
            </div>
            <div class="summary-item">
              <span class="summary-label">最低</span>
              <span class="summary-value low">{{ klineSummary.low.toFixed(2) }}</span>
            </div>
          </div>
        </div>
        <div class="chart-empty" v-else-if="!klineLoading && !klineError">
          <span>暂无历史走势数据</span>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else class="stock-empty">
      <p>暂无行情数据</p>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from '../../../shared/charts'
import { marketAPI } from '../api'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'
import {
  baseAxisLabel,
  baseSplitLine,
  baseTooltip,
  getChartPalette,
  useIsDark
} from '../../../shared/chartTheme'

export default {
  name: 'StockPopup',
  components: { SegmentedControl },
  props: {
    stockData: {
      type: Object,
      default: null
    },
    loading: {
      type: Boolean,
      default: false
    },
    error: {
      type: String,
      default: ''
    }
  },
  setup(props) {
    // ── K 线图表状态 ──────────────────────────────────────────
    const klineChartEl = ref(null)
    const klineData = ref([])
    const klineLoading = ref(false)
    const klineError = ref('')
    const klineSelectedRange = ref('1y')
    let klineChartInstance = null

    const klinePeriods = [
      { label: '近1月', value: '1m' },
      { label: '近3月', value: '3m' },
      { label: '近6月', value: '6m' },
      { label: '近1年', value: '1y' },
      { label: '全部', value: 'all' }
    ]

    // 按时间范围过滤 K 线数据
    const filteredKlineData = computed(() => {
      if (!klineData.value || klineData.value.length === 0) return []

      if (klineSelectedRange.value === 'all') {
        return [...klineData.value].sort((a, b) => a.timestamp - b.timestamp)
      }

      const now = new Date()
      let cutoff = new Date()
      const rangeMap = { '1m': -1, '3m': -3, '6m': -6, '1y': -12 }
      const months = rangeMap[klineSelectedRange.value] || -12
      cutoff.setMonth(now.getMonth() + months)

      const cutoffTs = cutoff.getTime()
      return klineData.value
        .filter(item => item.timestamp >= cutoffTs)
        .sort((a, b) => a.timestamp - b.timestamp)
    })

    // 区间汇总指标
    const klineSummary = computed(() => {
      const data = filteredKlineData.value
      if (data.length === 0) return null

      const closes = data.map(d => d.close).filter(v => v != null)
      if (closes.length === 0) return null

      const startPrice = closes[0]
      const endPrice = closes[closes.length - 1]
      const changePercent = startPrice !== 0 ? ((endPrice - startPrice) / startPrice) * 100 : 0
      const high = Math.max(...closes)
      const low = Math.min(...closes)

      return { startPrice, endPrice, changePercent, high, low }
    })

    // 获取 K 线数据
    const fetchKlineData = async (code) => {
      if (!code) return
      klineLoading.value = true
      klineError.value = ''
      klineData.value = []

      try {
        const response = await marketAPI.getStockKline(code, {
          period: 'daily',
          adjust: 'qfq',
          endDate: new Date().toISOString().slice(0, 10).replace(/-/g, '')
        })
        if (response.data?.success && Array.isArray(response.data?.data)) {
          klineData.value = response.data.data.map(item => ({
            ...item,
            timestamp: parseKlineDate(item.date),
            open: parseFloat(item.open) || null,
            close: parseFloat(item.close) || null,
            high: parseFloat(item.high) || null,
            low: parseFloat(item.low) || null,
            volume: parseFloat(item.volume) || null,
            amount: parseFloat(item.amount) || null,
            changePercent: parseFloat(item.changePercent) || null
          }))
        } else {
          klineError.value = response.data?.error || '获取走势数据失败'
        }
      } catch (err) {
        console.error('获取K线数据失败:', err)
        klineError.value = err.response?.data?.error || '网络请求失败，请稍后重试'
      } finally {
        klineLoading.value = false
      }
    }

    // 解析 K 线日期字符串为时间戳
    const parseKlineDate = (dateStr) => {
      if (!dateStr) return 0
      const s = String(dateStr)
      // 格式: YYYYMMDD 或 YYYY-MM-DD
      if (s.includes('-')) {
        return new Date(s).getTime()
      }
      if (s.length === 8) {
        const y = s.slice(0, 4)
        const m = s.slice(4, 6)
        const d = s.slice(6, 8)
        return new Date(`${y}-${m}-${d}`).getTime()
      }
      return new Date(s).getTime()
    }

    // 设置 K 线时间范围
    const setKlineRange = (range) => {
      klineSelectedRange.value = range
      nextTick(() => renderKlineChart())
    }

    const isDark = useIsDark()
    const getTrendColor = (data) => {
      const p = getChartPalette(isDark.value)
      if (data.length < 2) return { line: p.primary, area: [p.primaryArea, 'rgba(37,99,235,0)'] }
      const isUp = data[data.length - 1].close >= data[0].close
      return {
        line: isUp ? p.up : p.down,
        area: isUp ? [p.upArea, 'rgba(229,57,53,0)'] : [p.downArea, 'rgba(0,168,112,0)']
      }
    }

    // 渲染 ECharts K 线图
    const renderKlineChart = () => {
      const data = filteredKlineData.value
      if (!klineChartEl.value || data.length === 0) {
        if (klineChartInstance) {
          klineChartInstance.dispose()
          klineChartInstance = null
        }
        return
      }

      if (!klineChartInstance) {
        klineChartInstance = echarts.init(klineChartEl.value)
      }

      const dark = isDark.value
      const p = getChartPalette(dark)
      const colors = getTrendColor(data)
      const base = data.find(item => item.close > 0)?.close
      const closeSeries = data.map(item => [item.timestamp, base && item.close ? (item.close / base - 1) * 100 : null])
      const ohlcMap = {}
      data.forEach(item => { ohlcMap[item.timestamp] = item })

      const option = {
        backgroundColor: 'transparent',
        grid: { left: 8, right: 12, bottom: 8, top: 14, containLabel: true },
        tooltip: baseTooltip(dark, {
          formatter: function (params) {
            if (!params || params.length === 0) return ''
            const ts = params[0].value[0]
            const item = ohlcMap[ts]
            if (!item) return ''

            const date = new Date(ts)
            const dateStr = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
            const changeColor = (item.changePercent || 0) >= 0 ? p.up : p.down
            const changeSign = (item.changePercent || 0) >= 0 ? '+' : ''

            return `
              <div style="font-weight:600;margin-bottom:4px">${dateStr}</div>
              <div style="display:grid;grid-template-columns:auto 1fr;gap:2px 12px;font-size:12px">
                <span style="color:${p.textMuted}">区间涨跌</span><span>${params[0].value[1]?.toFixed(2) ?? '--'}%</span>
                <span style="color:${p.textMuted}">收盘</span><span style="font-weight:600">${item.close?.toFixed(2) || '--'}</span>
                <span style="color:${p.textMuted}">开盘</span><span>${item.open?.toFixed(2) || '--'}</span>
                <span style="color:${p.textMuted}">最高</span><span style="color:${p.up}">${item.high?.toFixed(2) || '--'}</span>
                <span style="color:${p.textMuted}">最低</span><span style="color:${p.down}">${item.low?.toFixed(2) || '--'}</span>
                <span style="color:${p.textMuted}">涨跌幅</span><span style="color:${changeColor}">${changeSign}${(item.changePercent || 0).toFixed(2)}%</span>
                <span style="color:${p.textMuted}">成交量</span><span>${formatKlineVolume(item.volume)}</span>
              </div>
            `
          }
        }),
        xAxis: {
          type: 'time',
          boundaryGap: false,
          axisLine: { onZero: false, lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark, {
            formatter: function (value) {
              const d = new Date(value)
              return `${d.getMonth() + 1}/${d.getDate()}`
            }
          }),
          splitLine: { show: false }
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: baseSplitLine(dark),
          axisLabel: baseAxisLabel(dark, { formatter: '{value}%' })
        },
        series: [
          {
            name: '区间涨跌',
            type: 'line',
            data: closeSeries,
            smooth: false,
            symbol: 'none',
            lineStyle: { width: 1.8, color: colors.line },
            areaStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: colors.area[0] },
                { offset: 1, color: colors.area[1] }
              ])
            },
            markLine: {
              silent: true,
              symbol: 'none',
              lineStyle: { type: 'dashed', color: p.muted, width: 1 },
              data: data.length > 0 ? [{
                yAxis: 0,
                label: { formatter: '0%', fontSize: 10, color: p.textMuted }
              }] : []
            }
          }
        ]
      }

      klineChartInstance.setOption(option, true)
    }

    const volumeUnit = computed(() => ['sh','sz','bj'].includes(props.stockData?.exchange) ? '手' : '股')
    // 格式化 K 线成交量
    const formatKlineVolume = (vol) => {
      if (vol == null || isNaN(vol)) return '--'
      if (vol >= 10000) return (vol / 10000).toFixed(1) + ' 万' + volumeUnit.value
      return vol.toFixed(0) + ' ' + volumeUnit.value
    }

    // 监听 stockData 变化，自动获取 K 线
    watch(() => props.stockData, (newData) => {
      if (newData && newData.code) {
        fetchKlineData(newData.code)
      }
    }, { immediate: false })

    // 窗口大小变化时重绘
    const handleResize = () => {
      if (klineChartInstance) {
        klineChartInstance.resize()
      }
    }

    onMounted(() => {
      window.addEventListener('resize', handleResize)
    })

    onUnmounted(() => {
      window.removeEventListener('resize', handleResize)
      if (klineChartInstance) {
        klineChartInstance.dispose()
        klineChartInstance = null
      }
    })

    // 监听过滤后的数据变化重绘
    watch([filteredKlineData, isDark], () => {
      nextTick(() => renderKlineChart())
    }, { immediate: false })

    // ── 原有的行情展示逻辑 ───────────────────────────────────
    const changeClass = computed(() => {
      if (!props.stockData) return ''
      const change = parseFloat(props.stockData.changePercent) || 0
      if (change > 0) return 'up'
      if (change < 0) return 'down'
      return ''
    })

    const exchangeLabel = computed(() => {
      const ex = props.stockData?.exchange
      if (!ex) return ''
      const map = { sh: '沪市', sz: '深市', bj: '北交所', hk: '港股', us: '美股' }
      return map[ex] || ex.toUpperCase()
    })

    const formatPrice = (val) => {
      const num = parseFloat(val)
      if (isNaN(num) || num === 0) return '--'
      return num.toFixed(2)
    }

    const formatChange = (val) => {
      const num = parseFloat(val)
      if (isNaN(num)) return '--'
      const prefix = num > 0 ? '+' : ''
      return prefix + num.toFixed(2)
    }

    const formatPercent = (val) => {
      const num = parseFloat(val)
      if (isNaN(num) || num === 0) return '--'
      const prefix = num > 0 ? '+' : ''
      return prefix + num.toFixed(2) + '%'
    }

    const formatVolume = (val) => {
      const num = parseFloat(val)
      if (isNaN(num) || num === 0) return '--'
      if (num >= 10000) return (num / 10000).toFixed(2) + ' 万' + volumeUnit.value
      return num.toFixed(0) + ' ' + volumeUnit.value
    }

    const formatAmount = (val) => {
      const num = parseFloat(val)
      if (isNaN(num) || num === 0) return '--'
      if (num >= 100000000) return (num / 100000000).toFixed(2) + ' 亿'
      if (num >= 10000) return (num / 10000).toFixed(2) + ' 万'
      return num.toFixed(2)
    }

    const formatPE = (val) => {
      const num = parseFloat(val)
      if (isNaN(num) || num === 0) return '--'
      return num.toFixed(2)
    }

    const formatMarketCap = (val) => {
      const num = parseFloat(val)
      if (isNaN(num) || num === 0) return '--'
      if (num >= 100000000) return (num / 100000000).toFixed(2) + ' 亿'
      if (num >= 10000) return (num / 10000).toFixed(2) + ' 万'
      return num.toFixed(2)
    }

    return {
      // 行情
      changeClass,
      exchangeLabel,
      formatPrice,
      formatChange,
      formatPercent,
      formatVolume,
      formatAmount,
      formatPE,
      formatMarketCap,
      // K线图表
      klineChartEl,
      klineData,
      klineLoading,
      klineError,
      klineSelectedRange,
      klinePeriods,
      filteredKlineData,
      klineSummary,
      setKlineRange
    }
  }
}
</script>

<style scoped>
.stock-popup { height: 100%; display: flex; flex-direction: column; color: var(--text-primary); }

.stock-loading { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; color: var(--text-tertiary); padding: 40px; }
.loading-spinner { width: 34px; height: 34px; border: 3px solid var(--glass-border-subtle); border-top-color: var(--accent-primary); border-radius: 50%; animation: spin 0.8s linear infinite; margin-bottom: 12px; }
@keyframes spin { to { transform: rotate(360deg); } }

.stock-error { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; color: var(--up-color); padding: 40px; }
.error-icon { font-size: 36px; margin-bottom: 10px; }

.stock-content { padding: 22px 24px; overflow-y: auto; flex: 1; }
.stock-header { margin-bottom: 16px; padding-bottom: 14px; border-bottom: 1px solid var(--glass-border-subtle); }
.stock-title h2 { margin: 0 0 8px 0; font-size: 21px; font-weight: 700; color: var(--text-primary); }

.stock-code {
  display: inline-block;
  font-variant-numeric: tabular-nums;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--accent-primary);
  background: var(--accent-primary-soft);
  border: 1px solid var(--accent-primary-border);
  padding: 2px 10px;
  border-radius: var(--radius-pill);
  margin-right: 8px;
}

.stock-exchange {
  font-size: 11.5px;
  color: var(--text-secondary);
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  padding: 2px 10px;
  border-radius: var(--radius-pill);
}

.stock-price-section {
  text-align: center;
  padding: 18px 0;
  margin-bottom: 18px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-lg);
}

.current-price { font-size: 38px; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.2; color: var(--text-primary); }
.current-price.up { color: var(--up-color); }
.current-price.down { color: var(--down-color); }

.price-change { display: flex; justify-content: center; gap: 14px; margin-top: 6px; font-size: 15px; font-weight: 600; font-variant-numeric: tabular-nums; }
.change-value.up, .change-percent.up { color: var(--up-color); }
.change-value.down, .change-percent.down { color: var(--down-color); }
.change-value:not(.up):not(.down), .change-percent:not(.up):not(.down) { color: var(--text-tertiary); }

.stock-detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0; border: 1px solid var(--glass-border-subtle); border-radius: var(--radius-md); overflow: hidden; }
.detail-item { display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; border-bottom: 1px solid var(--glass-border-subtle); background: var(--glass-bg-subtle); }
.detail-item:nth-child(odd) { border-right: 1px solid var(--glass-border-subtle); }
.detail-label { font-size: 12.5px; color: var(--text-tertiary); }
.detail-value { font-size: 13.5px; font-weight: 700; color: var(--text-primary); font-variant-numeric: tabular-nums; }
.detail-value.high { color: var(--up-color); }
.detail-value.low { color: var(--down-color); }

.stock-section { margin-top: 18px; }
.section-title { font-size: 13.5px; font-weight: 700; color: var(--text-primary); margin: 0 0 8px 0; padding-bottom: 6px; border-bottom: 1px solid var(--glass-border-subtle); }
.stock-empty { display: flex; align-items: center; justify-content: center; height: 100%; color: var(--text-tertiary); }

.chart-section { margin-top: 20px; }
.chart-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-wrap: wrap; gap: 8px; }
.chart-header .section-title { margin: 0; padding: 0; border: none; }
.chart-period-tabs { display: flex; gap: 3px; background: var(--glass-bg-subtle); padding: 3px; border-radius: var(--radius-pill); border: 1px solid var(--glass-border-subtle); }

.period-btn {
  padding: 3px 10px;
  font-size: 11px;
  font-weight: 500;
  border: none;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s;
}

.period-btn:hover { background: var(--glass-bg-hover); color: var(--text-primary); }
.period-btn.active { background: var(--accent-navy); color: var(--text-inverse); font-weight: 600; }

.chart-loading { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 24px; color: var(--text-tertiary); font-size: 13px; }
.chart-loading .loading-spinner { width: 20px; height: 20px; border-width: 2px; margin: 0; }
.chart-error { text-align: center; padding: 20px; color: var(--up-color); font-size: 13px; }
.chart-empty { text-align: center; padding: 20px; color: var(--text-tertiary); font-size: 13px; }
.chart-wrapper { display: flex; flex-direction: column; }
.kline-chart { width: 100%; height: 240px; }
.chart-summary { display: flex; justify-content: space-around; padding: 12px 8px 4px; border-top: 1px solid var(--glass-border-subtle); margin-top: 8px; }
.summary-item { text-align: center; }
.summary-label { display: block; font-size: 11px; color: var(--text-tertiary); margin-bottom: 2px; }
.summary-value { font-size: 13px; font-weight: 700; color: var(--text-primary); font-variant-numeric: tabular-nums; }
.summary-value.up, .summary-value.high { color: var(--up-color); }
.summary-value.down, .summary-value.low { color: var(--down-color); }
</style>
