<template>
  <div class="fund-comparison" :class="{ 'compact-mode': compact }">
    <div class="comparison-header">
      <h2>
        基金对比
        <span class="count-badge tabular-nums" v-if="selectedFunds.length">{{ selectedFunds.length }}/{{ maxFunds }}</span>
      </h2>
      <div class="header-actions" v-if="selectedFunds.length > 0">
        <button 
          class="btn btn-clear" 
          @click="clearSelection" 
          :disabled="selectedFunds.length === 0"
        >
          清空
        </button>
      </div>
    </div>

    <!-- 空状态提示 -->
    <div v-if="selectedFunds.length === 0" class="empty-compare-hint">
      <span class="hint-icon">👆</span>
      <span>点击自选基金的 <strong>+</strong> 按钮添加对比</span>
    </div>

    <!-- 基金选择区域 -->
    <div class="selection-area" v-if="selectedFunds.length > 0">
      <div class="selection-tags">
        <div 
          v-for="fund in selectedFunds" 
          :key="fund.code" 
          class="fund-tag"
          :style="{ borderColor: fund.color }"
        >
          <span class="tag-color" :style="{ background: fund.color }"></span>
          <span class="tag-name">{{ fund.name }}</span>
          <span class="tag-code">({{ fund.code }})</span>
          <button class="tag-remove" @click="removeFund(fund.code)">×</button>
        </div>
        <div v-if="selectedFunds.length < maxFunds" class="add-fund-hint">
          <span>还可添加{{ maxFunds - selectedFunds.length }}只</span>
        </div>
      </div>
    </div>

    <!-- 对比内容区域（紧凑模式下隐藏详细内容） -->
    <div class="comparison-content" v-if="selectedFunds.length >= 2 && !compact">
      <!-- 净值走势图表 -->
      <div class="chart-section">
        <div class="section-header">
          <h3>净值走势对比</h3>
          <SegmentedControl
            v-model="selectedRange"
            :items="timeRanges"
            aria-label="对比时间范围"
            size="xs"
          />
        </div>
        <div class="chart-container">
          <div v-if="loading" class="chart-loading">
            <div class="spinner"></div>
            <span>加载数据中...</span>
          </div>
          <div ref="chartEl" class="chart-el"></div>
        </div>
      </div>

      <!-- 多维度数据对比表格 -->
      <div class="data-table-section">
        <h3>📋 多维度对比</h3>
        <div class="table-wrapper">
          <table class="comparison-table">
            <thead>
              <tr>
                <th class="sticky-col">指标</th>
                <th v-for="fund in selectedFunds" :key="fund.code">
                  <div class="fund-header">
                    <span class="color-dot" :style="{ background: fund.color }"></span>
                    <span class="fund-name-th">{{ fund.name }}</span>
                  </div>
                </th>
              </tr>
            </thead>
            <tbody>
              <!-- 收益率指标 -->
              <tr class="section-row">
                <td colspan="100%" class="section-title">📈 收益率</td>
              </tr>
              <tr>
                <td class="sticky-col">近3月</td>
                <td v-for="fund in selectedFunds" :key="fund.code" :class="getValueClass(fund.returns?.m3)">
                  {{ formatReturn(fund.returns?.m3) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">近6月</td>
                <td v-for="fund in selectedFunds" :key="fund.code" :class="getValueClass(fund.returns?.m6)">
                  {{ formatReturn(fund.returns?.m6) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">近1年</td>
                <td v-for="fund in selectedFunds" :key="fund.code" :class="getValueClass(fund.returns?.y1)">
                  {{ formatReturn(fund.returns?.y1) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">近3年</td>
                <td v-for="fund in selectedFunds" :key="fund.code" :class="getValueClass(fund.returns?.y3)">
                  {{ formatReturn(fund.returns?.y3) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">成立来</td>
                <td v-for="fund in selectedFunds" :key="fund.code" :class="getValueClass(fund.returns?.all)">
                  {{ formatReturn(fund.returns?.all) }}
                </td>
              </tr>
              
              <!-- 基金基本信息 -->
              <tr class="section-row">
                <td colspan="100%" class="section-title">💼 基金信息</td>
              </tr>
              <tr>
                <td class="sticky-col">基金规模</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ fund.scale || '--' }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">基金类型</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ fund.fundType || '--' }}
                </td>
              </tr>
              
              <!-- 风险指标 -->
              <tr class="section-row">
                <td colspan="100%" class="section-title">⚠️ 风险指标</td>
              </tr>
              <tr>
                <td class="sticky-col">最大回撤(近1年)</td>
                <td v-for="fund in selectedFunds" :key="fund.code" class="negative">
                  {{ formatDrawdown(fund.riskMetrics?.max_drawdown_1y) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">最大回撤(近3年)</td>
                <td v-for="fund in selectedFunds" :key="fund.code" class="negative">
                  {{ formatDrawdown(fund.riskMetrics?.max_drawdown_3y) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">夏普比率(近1年)</td>
                <td v-for="fund in selectedFunds" :key="fund.code" :class="getSharpeClass(fund.riskMetrics?.sharpe_ratio_1y)">
                  {{ formatSharpe(fund.riskMetrics?.sharpe_ratio_1y) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">夏普比率(近3年)</td>
                <td v-for="fund in selectedFunds" :key="fund.code" :class="getSharpeClass(fund.riskMetrics?.sharpe_ratio_3y)">
                  {{ formatSharpe(fund.riskMetrics?.sharpe_ratio_3y) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">年化波动率(近1年)</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ formatVolatility(fund.riskMetrics?.volatility_1y) }}
                </td>
              </tr>
              
              <!-- 评分指标 -->
              <tr class="section-row">
                <td colspan="100%" class="section-title">⭐ 评分指标</td>
              </tr>
              <tr>
                <td class="sticky-col">综合评分</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  <span class="score-badge" :class="getScoreClass(fund.evaluation?.avgScore)">
                    {{ fund.evaluation?.avgScore ?? '--' }}
                  </span>
                </td>
              </tr>
              <tr>
                <td class="sticky-col">选证能力</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ getEvalScore(fund, 0) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">收益率</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ getEvalScore(fund, 1) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">抗风险</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ getEvalScore(fund, 2) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">稳定性</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ getEvalScore(fund, 3) }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">择时能力</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ getEvalScore(fund, 4) }}
                </td>
              </tr>
              
              <!-- 基金经理 -->
              <tr class="section-row">
                <td colspan="100%" class="section-title">👤 基金经理</td>
              </tr>
              <tr>
                <td class="sticky-col">基金经理</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ fund.manager?.name || '--' }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">从业经验</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ fund.manager?.experience || '--' }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">管理规模</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  {{ fund.manager?.managedSize || '--' }}
                </td>
              </tr>
              <tr>
                <td class="sticky-col">经理评分</td>
                <td v-for="fund in selectedFunds" :key="fund.code">
                  <span v-if="fund.manager?.avgScore" class="score-badge" :class="getScoreClass(fund.manager.avgScore)">
                    {{ fund.manager.avgScore }}
                  </span>
                  <span v-else>--</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- 单只基金提示 -->
    <div v-else-if="selectedFunds.length === 1" class="single-fund-hint">
      <p>👈 请再选择至少1只基金进行对比</p>
    </div>
  </div>
</template>

<script>
import { ref, watch, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from '../../../shared/charts'
import { fundAPI } from '../../funds/api'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'
import {
  baseAxisLabel,
  baseLegend,
  baseSplitLine,
  baseTooltip,
  getChartPalette,
  useIsDark
} from '../../../shared/chartTheme'

export default {
  name: 'FundComparison',
  components: { SegmentedControl },
  props: {
    compareFunds: {
      type: Array,
      default: () => []
    },
    compact: {
      type: Boolean,
      default: false
    }
  },
  emits: ['remove-fund', 'clear-funds'],
  setup(props, { emit }) {
    const chartEl = ref(null)
    const selectedRange = ref('1y')
    const loading = ref(false)
    const maxFunds = 5
    let chartInstance = null

    const isDark = useIsDark()
    const colors = ['#2563eb', '#64748b', '#0ea5e9', '#e53935', '#00a870', '#93c5fd', '#d97706', '#475569']

    const timeRanges = [
      { label: '近3月', value: '3m' },
      { label: '近6月', value: '6m' },
      { label: '近1年', value: '1y' },
      { label: '近3年', value: '3y' },
      { label: '成立来', value: 'all' }
    ]

    const selectedFunds = ref([])

    // 获取基金对比数据（使用缓存API）
    const fetchFundCompareData = async (fundCode) => {
      try {
        const response = await fundAPI.getFundCompareData(fundCode)
        return response.data
      } catch (error) {
        console.error(`获取基金 ${fundCode} 对比数据失败:`, error)
        return null
      }
    }

    // 将后端数据转换为统一格式 {x: timestamp, y: value}
    const normalizeData = (data) => {
      if (!data || data.length === 0) return []
      return data.map(item => ({
        x: new Date(item.date).getTime(),
        y: item.net_worth
      })).filter(item => !isNaN(item.x) && item.y !== null && item.y !== undefined)
    }

    // 计算收益率
    const calculateReturns = (trendData) => {
      if (!trendData || trendData.length === 0) return {}
      
      const sortedData = [...trendData].sort((a, b) => a.x - b.x)
      const latestValue = sortedData[sortedData.length - 1].y
      const now = Date.now()

      const getReturnForPeriod = (months) => {
        let targetTime
        if (months === 'all') {
          targetTime = sortedData[0].x
        } else {
          const date = new Date(now)
          date.setMonth(date.getMonth() - months)
          targetTime = date.getTime()
        }
        
        let closest = sortedData[0]
        for (const item of sortedData) {
          if (item.x >= targetTime) {
            closest = item
            break
          }
        }
        
        if (closest.y === 0) return null
        return ((latestValue - closest.y) / closest.y * 100).toFixed(2)
      }

      return {
        m3: getReturnForPeriod(3),
        m6: getReturnForPeriod(6),
        y1: getReturnForPeriod(12),
        y3: getReturnForPeriod(36),
        all: getReturnForPeriod('all')
      }
    }

    // 加载基金完整数据（使用缓存API）
    const loadFundData = async (fund) => {
      // 获取对比数据（包含走势、详情、风险指标）
      const data = await fetchFundCompareData(fund.code)
      
      if (!data) return fund
      
      // 处理走势数据
      if (data.net_worth_trend && data.net_worth_trend.length > 0) {
        fund.trendData = normalizeData(data.net_worth_trend)
        fund.returns = calculateReturns(fund.trendData)
      }
      
      // 基本信息
      const basicInfo = data.basic_info || {}
      fund.fundType = basicInfo.fund_type || '--'
      
      // 规模波动数据 - 结构是 series: [{y: value, mom: "..."}, ...]
      const scaleData = data.scale_fluctuation || {}
      if (scaleData.series && scaleData.series.length > 0) {
        const latestItem = scaleData.series[scaleData.series.length - 1]
        if (latestItem && latestItem.y !== undefined && latestItem.y !== null) {
          fund.scale = latestItem.y.toFixed(2) + '亿'
        } else {
          fund.scale = '--'
        }
      }

      // 风险指标
      fund.riskMetrics = data.risk_metrics || {}
      
      // 数据来源标记
      fund.dataSource = data.data_source || 'unknown'
      fund.cacheTime = data.cache_time

      // 基金评价数据 - categories: ["选证能力","收益率","抗风险","稳定性","择时能力"]
      const evalData = data.performance_evaluation || {}
      fund.evaluation = {
        avgScore: evalData.avr || null,
        data: evalData.data || [],
        categories: evalData.categories || []
      }

      // 基金经理信息
      const managers = data.fund_managers || []
      if (managers.length > 0) {
        const manager = managers[0]
        fund.manager = {
          name: manager.name || '--',
          experience: manager.work_experience || '--',
          managedSize: manager.managed_fund_size || '--',
          avgScore: manager.ability_assessment?.average_score || null
        }
      }

      return fund
    }

    // 过滤数据按时间范围
    const filterByDate = (data, range) => {
      if (!data || data.length === 0) return []
      
      const now = new Date()
      let startDate = new Date(0)

      if (range === '3m') {
        startDate = new Date(now.getTime())
        startDate.setMonth(startDate.getMonth() - 3)
      } else if (range === '6m') {
        startDate = new Date(now.getTime())
        startDate.setMonth(startDate.getMonth() - 6)
      } else if (range === '1y') {
        startDate = new Date(now.getTime())
        startDate.setFullYear(startDate.getFullYear() - 1)
      } else if (range === '3y') {
        startDate = new Date(now.getTime())
        startDate.setFullYear(startDate.getFullYear() - 3)
      }

      return data.filter(item => item.x >= startDate.getTime())
    }

    // 转换为百分比变化
    const toPercentChange = (data) => {
      if (!data || data.length === 0) return []
      const sortedData = [...data].sort((a, b) => a.x - b.x)
      const startVal = sortedData[0].y
      if (startVal === 0) return []
      
      return sortedData.map(item => [
        item.x,
        parseFloat(((item.y - startVal) / startVal * 100).toFixed(2))
      ])
    }

    // 初始化图表
    const initChart = () => {
      if (!chartEl.value) return
      
      const rect = chartEl.value.getBoundingClientRect()
      if (rect.width === 0 || rect.height === 0) {
        setTimeout(initChart, 100)
        return
      }
      
      if (chartInstance) {
        chartInstance.dispose()
      }
      chartInstance = echarts.init(chartEl.value)
      updateChart()
    }

    // 更新图表
    const updateChart = () => {
      if (!chartInstance || selectedFunds.value.length < 2) return

      const series = []
      
      selectedFunds.value.forEach((fund) => {
        if (!fund.trendData || fund.trendData.length === 0) return
        
        const filteredData = filterByDate(fund.trendData, selectedRange.value)
        const percentData = toPercentChange(filteredData)
        
        if (percentData.length > 0) {
          series.push({
            name: fund.name,
            type: 'line',
            data: percentData,
            smooth: true,
            symbol: 'none',
            lineStyle: { width: 2, color: fund.color },
            itemStyle: { color: fund.color }
          })
        }
      })

      if (series.length === 0) return

      const dark = isDark.value
      const p = getChartPalette(dark)
      const option = {
        backgroundColor: 'transparent',
        tooltip: baseTooltip(dark, {
          formatter: function (params) {
            let res = '<div style="font-weight:600;margin-bottom:4px;">' +
                      echarts.format.formatTime('yyyy-MM-dd', params[0].value[0]) + '</div>'
            params.forEach(item => {
              const val = item.value[1]
              const color = val >= 0 ? p.up : p.down
              res += `<div style="display:flex;align-items:center;margin:2px 0;gap:8px;">
                <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${item.color};"></span>
                <span style="flex:1;">${item.seriesName}</span>
                <span style="font-weight:600;color:${color};">${val >= 0 ? '+' : ''}${val}%</span>
              </div>`
            })
            return res
          }
        }),
        legend: baseLegend(dark, {
          show: true,
          top: 0,
          bottom: undefined,
          data: selectedFunds.value.map(f => f.name)
        }),
        grid: {
          left: 8,
          right: 12,
          bottom: 8,
          top: 36,
          containLabel: true
        },
        xAxis: {
          type: 'time',
          boundaryGap: false,
          axisLine: { lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark, { formatter: '{MM}-{dd}' })
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: baseSplitLine(dark),
          axisLabel: baseAxisLabel(dark, { formatter: '{value}%' })
        },
        series: series
      }

      chartInstance.setOption(option, true)
    }

    const setTimeRange = (range) => {
      selectedRange.value = range
      updateChart()
    }

    const removeFund = (fundCode) => {
      emit('remove-fund', fundCode)
    }

    const clearSelection = () => {
      emit('clear-funds')
    }

    const getValueClass = (value) => {
      if (value === null || value === undefined || value === '--') return ''
      const num = parseFloat(value)
      if (num > 0) return 'positive'
      if (num < 0) return 'negative'
      return ''
    }

    const getSharpClass = (value) => {
      if (value === null || value === undefined) return ''
      const num = parseFloat(value)
      if (num >= 1) return 'positive'
      if (num < 0) return 'negative'
      return ''
    }

    const getScoreClass = (score) => {
      if (!score) return ''
      if (score >= 80) return 'score-high'
      if (score >= 60) return 'score-mid'
      return 'score-low'
    }

    const formatReturn = (value) => {
      if (value === null || value === undefined) return '--'
      const num = parseFloat(value)
      return (num >= 0 ? '+' : '') + value + '%'
    }

    // 格式化最大回撤
    const formatDrawdown = (value) => {
      if (value === null || value === undefined) return '--'
      return '-' + value.toFixed(2) + '%'
    }

    // 格式化夏普比率
    const formatSharpe = (value) => {
      if (value === null || value === undefined) return '--'
      return value.toFixed(2)
    }

    // 格式化波动率
    const formatVolatility = (value) => {
      if (value === null || value === undefined) return '--'
      return value.toFixed(2) + '%'
    }

    // 夏普比率样式类
    const getSharpeClass = (value) => {
      if (value === null || value === undefined) return ''
      if (value >= 1) return 'positive'
      if (value >= 0) return ''
      return 'negative'
    }

    const getEvalScore = (fund, index) => {
      if (!fund.evaluation?.data || !fund.evaluation.data[index]) return '--'
      return fund.evaluation.data[index].toFixed(1)
    }

    // 监听比较基金列表变化
    watch(() => props.compareFunds, async (newFunds) => {
      if (!newFunds || newFunds.length === 0) {
        selectedFunds.value = []
        return
      }
      
      loading.value = true
      
      const updatedFunds = []
      for (let i = 0; i < newFunds.length; i++) {
        const fund = newFunds[i]
        const existing = selectedFunds.value.find(f => f.code === fund.code)
        
        if (existing) {
          existing.color = colors[i % colors.length]
          updatedFunds.push(existing)
        } else {
          const newFund = {
            code: fund.code,
            name: fund.name,
            color: colors[i % colors.length],
            trendData: null,
            returns: {},
            evaluation: {},
            manager: null,
            scale: '--',
            fundType: '--',
            riskMetrics: {},
            dataSource: null,
            cacheTime: null
          }
          await loadFundData(newFund)
          updatedFunds.push(newFund)
        }
      }
      
      selectedFunds.value = updatedFunds
      loading.value = false
      
      await nextTick()
      
      if (selectedFunds.value.length >= 2) {
        setTimeout(() => initChart(), 50)
      }
    }, { immediate: true, deep: true })

    watch([selectedRange, isDark], () => updateChart())

    const handleResize = () => chartInstance?.resize()
    onMounted(() => {
      window.addEventListener('resize', handleResize)
    })

    onUnmounted(() => {
      if (chartInstance) chartInstance.dispose()
      window.removeEventListener('resize', handleResize)
    })

    return {
      chartEl,
      selectedFunds,
      selectedRange,
      timeRanges,
      loading,
      maxFunds,
      setTimeRange,
      removeFund,
      clearSelection,
      getValueClass,
      getSharpClass,
      getScoreClass,
      formatReturn,
      formatDrawdown,
      formatSharpe,
      formatVolatility,
      getSharpeClass,
      getEvalScore
    }
  }
}
</script>

<style scoped>
.fund-comparison {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  margin-bottom: 16px;
  overflow: hidden;
  color: var(--text-primary);
}

.fund-comparison.compact-mode { margin-bottom: 0; box-shadow: none; border-radius: 0; border: none; background: transparent; }
.fund-comparison.compact-mode .comparison-header { padding: 10px 12px; }
.fund-comparison.compact-mode .comparison-header h2 { font-size: 14px; }
.fund-comparison.compact-mode .selection-area { padding: 8px 12px; }
.fund-comparison.compact-mode .fund-tag { padding: 4px 8px; font-size: 12px; }
.fund-comparison.compact-mode .tag-code { display: none; }
.fund-comparison.compact-mode .add-fund-hint { font-size: 11px; }

.empty-compare-hint {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  padding: 12px 16px; background: var(--glass-bg-subtle); color: var(--text-secondary);
  font-size: 13px; border-top: 1px solid var(--glass-border-subtle);
}
.empty-compare-hint .hint-icon { font-size: 15px; }
.fund-comparison.compact-mode .empty-compare-hint { padding: 10px 12px; font-size: 12px; }

.comparison-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 16px 20px; border-bottom: 1px solid var(--glass-border-subtle);
  background: transparent;
}
.comparison-header h2 { display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 700; color: var(--text-primary); margin: 0; }
.header-icon { font-size: 17px; }
.count-badge { background: var(--accent-violet-soft); color: var(--accent-violet); padding: 2px 10px; border-radius: var(--radius-pill); font-size: 11.5px; font-weight: 700; }

.btn { padding: 6px 14px; border: 1px solid var(--glass-border-subtle); border-radius: var(--radius-pill); cursor: pointer; font-size: 12.5px; font-weight: 600; transition: all 0.18s; }
.btn:disabled { opacity: 0.45; cursor: not-allowed; }
.btn-clear { background: var(--glass-bg-subtle); color: var(--text-secondary); }
.btn-clear:hover:not(:disabled) { background: var(--glass-bg-hover); color: var(--text-primary); }

.selection-area { padding: 12px 20px; background: var(--glass-bg-subtle); border-bottom: 1px solid var(--glass-border-subtle); }
.selection-tags { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; min-height: 32px; }
.fund-tag { display: flex; align-items: center; gap: 6px; padding: 5px 12px; background: var(--glass-bg-card); border: 1.5px solid; border-radius: var(--radius-pill); font-size: 12.5px; }
.tag-color { width: 8px; height: 8px; border-radius: 50%; }
.tag-name { color: var(--text-primary); font-weight: 600; max-width: 110px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tag-code { color: var(--text-tertiary); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.tag-remove { background: none; border: none; color: var(--text-tertiary); cursor: pointer; font-size: 15px; line-height: 1; padding: 0 2px; }
.tag-remove:hover { color: var(--up-color); }
.add-fund-hint { color: var(--text-tertiary); font-size: 12.5px; }
.single-fund-hint { padding: 20px; text-align: center; color: var(--text-tertiary); }

.comparison-content { padding: 0; }
.chart-section { padding: 16px 20px; border-bottom: 1px solid var(--glass-border-subtle); }
.section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.section-header h3 { font-size: 14.5px; font-weight: 700; color: var(--text-primary); margin: 0; }

.time-ranges { display: flex; gap: 4px; background: var(--glass-bg-subtle); padding: 3px; border-radius: var(--radius-pill); border: 1px solid var(--glass-border-subtle); }
.range-item { padding: 4px 12px; color: var(--text-secondary); cursor: pointer; font-size: 12px; font-weight: 500; border-radius: var(--radius-pill); transition: all 0.18s; }
.range-item:hover { background: var(--glass-bg-hover); color: var(--text-primary); }
.range-item.active { background: var(--accent-navy); color: var(--text-inverse); font-weight: 600; }

.chart-container { position: relative; height: 260px; }
.chart-el { width: 100%; height: 100%; }
.chart-loading { position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); display: flex; flex-direction: column; align-items: center; gap: 10px; color: var(--text-tertiary); }
.spinner { width: 24px; height: 24px; border: 2.5px solid var(--glass-border-subtle); border-top-color: var(--accent-primary); border-radius: 50%; animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.data-table-section { padding: 16px 20px 20px; }
.data-table-section h3 { font-size: 14.5px; font-weight: 700; color: var(--text-primary); margin: 0 0 12px 0; }
.table-wrapper { overflow-x: auto; border: 1px solid var(--glass-border-subtle); border-radius: var(--radius-md); }
.comparison-table { width: 100%; border-collapse: collapse; font-size: 12.5px; min-width: 600px; font-variant-numeric: tabular-nums; }
.comparison-table th, .comparison-table td { padding: 10px 12px; text-align: center; border-bottom: 1px solid var(--glass-border-subtle); color: var(--text-primary); }
.comparison-table th { background: var(--glass-bg-subtle); color: var(--text-secondary); font-weight: 600; position: sticky; top: 0; z-index: 1; }
.sticky-col { position: sticky; left: 0; background: var(--glass-bg-card-strong); text-align: left !important; font-weight: 600; color: var(--text-primary); min-width: 96px; z-index: 1; }
.section-row td { background: var(--bg-subtle) !important; font-weight: 600; color: var(--text-secondary); text-align: left !important; padding: 8px 12px; }
.section-title { font-size: 12px; }
.fund-header { display: flex; align-items: center; justify-content: center; gap: 6px; }
.fund-name-th { max-width: 110px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.color-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }

.positive { color: var(--up-color); font-weight: 600; }
.negative { color: var(--down-color); font-weight: 600; }

.score-badge { display: inline-block; padding: 2px 10px; border-radius: var(--radius-pill); font-size: 11.5px; font-weight: 700; }
.score-high { background: var(--up-bg); color: var(--up-color); }
.score-mid { background: var(--warning-bg); color: var(--warning-color); }
.score-low { background: var(--down-bg); color: var(--down-color); }

@media (max-width: 768px) {
  .comparison-table { font-size: 12px; }
  .comparison-table th, .comparison-table td { padding: 8px; }
  .tag-name { max-width: 60px; }
  .section-header { flex-direction: column; gap: 10px; align-items: flex-start; }
}
</style>
