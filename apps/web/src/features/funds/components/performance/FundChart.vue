<template>
  <section class="chart-card ui-card">
    <header class="chart-header">
      <SegmentedControl
        v-model="activeTab"
        :items="chartTabs"
        aria-label="图表维度"
        size="sm"
      />
      <SegmentedControl
        v-model="selectedRange"
        :items="timeRanges"
        aria-label="时间范围"
        size="xs"
      />
    </header>

    <div class="chart-summary">
      <template v-if="['performance','reinvest'].includes(activeTab)">
        <div class="summary-stat">
          <span class="legend-bar" :style="{ background: 'var(--accent)' }"></span>
          <span class="stat-label">{{ activeTab === 'reinvest' ? '按除息日净值再投' : '区间涨跌' }}</span>
          <strong class="stat-val tabular-nums" :class="changeClass">
            {{ signedFundChange }}
          </strong>
        </div>
        <span v-if="periodRangeText" class="period-meta tabular-nums">{{ periodRangeText }}</span>
      </template>

      <template v-else-if="activeTab === 'drawdown'">
        <div class="summary-stat">
          <span class="legend-bar" :style="{ background: 'var(--down)' }"></span>
          <span class="stat-label">最大回撤</span>
          <strong class="stat-val tabular-nums ui-text-down">-{{ maxDrawdownInfo.val }}%</strong>
        </div>
        <div class="summary-stat">
          <span class="legend-bar" :style="{ background: 'var(--up)' }"></span>
          <span class="stat-label">修复天数</span>
          <strong class="stat-val tabular-nums">
            {{ maxDrawdownInfo.days ? maxDrawdownInfo.days + ' 天' : '修复中' }}
          </strong>
        </div>
      </template>

      <template v-else-if="activeTab === 'comparison'">
        <div v-for="item in comparisonInfo" :key="item.name" class="summary-stat">
          <span class="legend-bar" :style="{ background: item.color }"></span>
          <span class="stat-label">{{ item.name }}</span>
        </div>
        <span v-if="!comparisonInfo.length" class="stat-label">暂无对比基准数据</span>
      </template>
    </div>

    <div class="chart-body">
      <div ref="chartEl" class="chart-el"></div>
    </div>
  </section>
</template>

<script>
import { escapeHtml } from '../../../../shared/content'
import { ref, computed } from 'vue'
import * as echarts from '../../../../shared/charts'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import {
  baseAxisLabel,
  baseSplitLine,
  baseTooltip,
  getChartPalette,
  useEChart
} from '../../../../shared/chartTheme'

export default {
  name: 'FundChart',
  components: { SegmentedControl },
  props: {
    reinvested: { type: Array, default: () => [] },
    netWorthTrend: { type: Array, default: () => [] },
    grandTotal: { type: Array, default: () => [] }
  },
  setup(props) {
    const chartEl = ref(null)
    const activeTab = ref('performance')
    const selectedRange = ref('1y')

    const chartTabs = computed(() => [
      { label: '业绩走势', value: 'performance' },
      ...(props.reinvested.length ? [{ label: '复权净值', value: 'reinvest' }] : []),
      { label: '收益对比', value: 'comparison' },
      { label: '回撤修复', value: 'drawdown' }
    ])

    const timeRanges = [
      { label: '近1月', value: '1m' },
      { label: '近3月', value: '3m' },
      { label: '近6月', value: '6m' },
      { label: '近1年', value: '1y' },
      { label: '近3年', value: '3y' },
      { label: '全部', value: 'all' }
    ]

    const fundChange = ref('0.00')
    const periodRangeText = ref('')
    const maxDrawdownInfo = ref({ val: '0.00', days: 0 })
    const comparisonInfo = ref([])

    const signedFundChange = computed(() => {
      const n = parseFloat(fundChange.value)
      if (!Number.isFinite(n)) return '--'
      return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`
    })

    const changeClass = computed(() => {
      const n = parseFloat(fundChange.value)
      if (!Number.isFinite(n) || n === 0) return ''
      return n > 0 ? 'ui-text-up' : 'ui-text-down'
    })

    const filterByDate = (data, range) => {
      if (!data || data.length === 0) return []
      const now = new Date()
      let startDate = new Date(0)
      const nowTs = now.getTime()

      if (range === '1m') {
        startDate = new Date(nowTs)
        startDate.setMonth(startDate.getMonth() - 1)
      } else if (range === '3m') {
        startDate = new Date(nowTs)
        startDate.setMonth(startDate.getMonth() - 3)
      } else if (range === '6m') {
        startDate = new Date(nowTs)
        startDate.setMonth(startDate.getMonth() - 6)
      } else if (range === '1y') {
        startDate = new Date(nowTs)
        startDate.setFullYear(startDate.getFullYear() - 1)
      } else if (range === '3y') {
        startDate = new Date(nowTs)
        startDate.setFullYear(startDate.getFullYear() - 3)
      }

      const startTs = startDate.getTime()
      if (data[0] && data[0].date !== undefined && typeof data[0].date === 'string') {
        return data
          .map(item => {
            const ts = new Date(item.date).getTime()
            return isNaN(ts) ? null : [ts, item.value]
          })
          .filter(item => item !== null && item[0] >= startTs)
      }
      return data.filter(item => item && item.length >= 2 && typeof item[0] === 'number' && !isNaN(item[0]) && item[0] >= startTs)
    }

    const roundTo = (value, precision = 6) => {
      const factor = Math.pow(10, precision)
      return Math.round(value * factor) / factor
    }

    const getDecimalPlaces = (value) => {
      if (!isFinite(value)) return 0
      const text = String(value)
      if (text.includes('e-')) return Number(text.split('e-')[1])
      return (text.split('.')[1] || '').length
    }

    const getNiceStep = (rawStep) => {
      if (!isFinite(rawStep) || rawStep <= 0) return 1
      const magnitude = Math.pow(10, Math.floor(Math.log10(rawStep)))
      const fraction = rawStep / magnitude
      let nice = 10
      if (fraction <= 1) nice = 1
      else if (fraction <= 2) nice = 2
      else if (fraction <= 2.5) nice = 2.5
      else if (fraction <= 5) nice = 5
      return roundTo(nice * magnitude)
    }

    const getNiceYAxis = (values) => {
      const nums = values.filter(v => typeof v === 'number' && isFinite(v))
      if (!nums.length) return {}
      let min = Math.min(...nums)
      let max = Math.max(...nums)
      if (min === max) {
        const pad = Math.max(Math.abs(min) * 0.1, 1)
        min -= pad
        max += pad
      }
      const pad = Math.max((max - min) * 0.08, 0.05)
      const interval = getNiceStep((max - min + pad * 2) / 5)
      const precision = Math.max(getDecimalPlaces(interval), 0)
      return {
        min: roundTo(Math.floor((min - pad) / interval) * interval, precision),
        max: roundTo(Math.ceil((max + pad) / interval) * interval, precision),
        interval
      }
    }

    const formatAxisLabel = (value, unit = '%') => {
      const num = Number(value)
      if (!isFinite(num)) return ''
      const abs = Math.abs(num)
      const decimals = abs >= 10 ? 0 : abs >= 1 ? 1 : 2
      return `${num.toFixed(decimals).replace(/\.0+$/, '').replace(/(\.\d*?)0+$/, '$1')}${unit}`
    }

    const processData = () => {
      const rawData = (activeTab.value === 'reinvest' ? props.reinvested : props.netWorthTrend || [])
        .filter(item => item && typeof item.x === 'number' && !isNaN(item.x) && typeof item.y === 'number' && !isNaN(item.y))
        .map(item => [item.x, item.y])
      const filtered = filterByDate(rawData, selectedRange.value).slice().sort((a, b) => a[0] - b[0])

      if (!filtered.length) {
        periodRangeText.value = ''
        return { chartData: [], drawdownInfo: null, useRawValues: false }
      }

      const startFmt = echarts.format.formatTime('yyyy-MM-dd', filtered[0][0])
      const endFmt = echarts.format.formatTime('yyyy-MM-dd', filtered[filtered.length - 1][0])
      periodRangeText.value = `${startFmt} 至 ${endFmt}`

      const startVal = filtered[0][1]
      const endVal = filtered[filtered.length - 1][1]
      fundChange.value = startVal !== 0 ? (((endVal - startVal) / startVal) * 100).toFixed(2) : '0.00'

      const toPercent = (val) => startVal !== 0 ? parseFloat((((val - startVal) / startVal) * 100).toFixed(4)) : 0
      const percentTrend = filtered.map(item => [item[0], toPercent(item[1])])
      const pctValues = percentTrend.map(p => p[1])
      const useRawValues = activeTab.value === 'reinvest' || Math.max(...pctValues) - Math.min(...pctValues) < 0.0001
      const chartData = useRawValues ? filtered.map(item => [item[0], item[1]]) : percentTrend

      let curMaxdd = 0
      let globalPeakIndex = 0
      let globalValleyIndex = 0
      let runningPeakValue = -Infinity
      let runningPeakIndex = 0

      for (let i = 0; i < filtered.length; i++) {
        const val = filtered[i][1]
        if (val > runningPeakValue) {
          runningPeakValue = val
          runningPeakIndex = i
        }
        const dd = (runningPeakValue - val) / runningPeakValue
        if (dd > curMaxdd) {
          curMaxdd = dd
          globalPeakIndex = runningPeakIndex
          globalValleyIndex = i
        }
      }

      let recoveryIndex = -1
      const peakValRaw = filtered[globalPeakIndex][1]
      for (let i = globalPeakIndex + 1; i < filtered.length; i++) {
        if (filtered[i][1] >= peakValRaw) {
          recoveryIndex = i
          break
        }
      }

      const peakDate = filtered[globalPeakIndex][0]
      const valleyDate = filtered[globalValleyIndex][0]
      const recoveryDate = recoveryIndex !== -1 ? filtered[recoveryIndex][0] : null
      const days = recoveryDate ? Math.ceil((recoveryDate - peakDate) / (1000 * 3600 * 24)) : null

      const ddInfo = {
        val: (curMaxdd * 100).toFixed(2),
        peakDate,
        valleyDate,
        recoveryDate,
        days,
        peakValue: toPercent(peakValRaw),
        valleyValue: toPercent(filtered[globalValleyIndex][1]),
        recoveryValue: recoveryIndex !== -1 ? toPercent(filtered[recoveryIndex][1]) : null
      }
      maxDrawdownInfo.value = ddInfo

      return { chartData, drawdownInfo: ddInfo, useRawValues }
    }

    const buildOption = (dark) => {
      const p = getChartPalette(dark)
      const option = {
        grid: { left: 10, right: 16, top: 18, bottom: 10, containLabel: true },
        tooltip: baseTooltip(dark),
        xAxis: {
          type: 'time',
          boundaryGap: false,
          axisLine: { lineStyle: { color: p.axisLine } },
          axisTick: { show: false },
          axisLabel: baseAxisLabel(dark)
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: baseSplitLine(dark),
          axisLabel: baseAxisLabel(dark, { formatter: v => formatAxisLabel(v, '%') })
        },
        series: []
      }

      if (['performance','reinvest'].includes(activeTab.value)) {
        const { chartData, useRawValues } = processData()
        const unit = useRawValues ? '' : '%'
        option.series.push({
          name: '本基金',
          type: 'line',
          data: chartData,
          smooth: false,
          symbol: 'none',
          lineStyle: { width: 2, color: p.primary },
          itemStyle: { color: p.primary },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: p.primaryArea },
              { offset: 1, color: 'rgba(37, 99, 235, 0)' }
            ])
          }
        })
        const values = chartData.map(pt => Number(pt[1]))
        Object.assign(option.yAxis, getNiceYAxis(values), {
          axisLabel: baseAxisLabel(dark, { formatter: v => formatAxisLabel(v, unit) })
        })
        option.tooltip.formatter = (params) => {
          if (!params?.length) return ''
          const date = echarts.format.formatTime('yyyy-MM-dd', params[0].value[0])
          const val = Number(params[0].value[1])
          const text = isFinite(val) ? val.toFixed(useRawValues ? 4 : 2) : params[0].value[1]
          return `<div style="font-weight:600;margin-bottom:4px;">${date}</div><div>${params[0].marker} 本基金: <strong>${text}${unit}</strong></div>`
        }
      } else if (activeTab.value === 'comparison') {
        const comparisonData = props.grandTotal || []
        const palette = [p.primary, p.secondary, p.primaryLight, p.up, p.down]
        comparisonInfo.value = comparisonData.map((item, idx) => ({
          name: item.name,
          color: palette[idx % palette.length]
        }))
        option.series = comparisonData.map((item, idx) => {
          const isMain = String(item.name || '').includes('本基金')
          return {
            name: item.name,
            type: 'line',
            data: filterByDate(item.data || [], selectedRange.value),
            smooth: false,
            symbol: 'none',
            lineStyle: { width: isMain ? 2.2 : 1.5, color: palette[idx % palette.length] },
            itemStyle: { color: palette[idx % palette.length] },
            z: isMain ? 3 : 2
          }
        })
        const values = option.series.flatMap(s => (s.data || []).map(pt => Array.isArray(pt) ? Number(pt[1]) : Number(pt)))
        Object.assign(option.yAxis, getNiceYAxis(values))
        option.tooltip.formatter = (params) => {
          if (!params?.length) return ''
          let res = `<div style="font-weight:600;margin-bottom:4px;">${echarts.format.formatTime('yyyy-MM-dd', params[0].value[0])}</div>`
          params.forEach(item => {
            const val = Number(item.value[1])
            res += `<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
              <span>${item.marker} ${escapeHtml(item.seriesName)}</span>
              <strong>${isFinite(val) ? val.toFixed(2) : item.value[1]}%</strong>
            </div>`
          })
          return res
        }
      } else if (activeTab.value === 'drawdown') {
        const { chartData, drawdownInfo } = processData()
        if (chartData.length) {
          const seriesData = {
            name: '本基金',
            type: 'line',
            data: chartData,
            smooth: false,
            symbol: 'none',
            lineStyle: { width: 1.8, color: p.primary },
            itemStyle: { color: p.primary },
            markArea: {
              itemStyle: { color: p.upArea },
              data: []
            },
            markPoint: {
              symbol: 'circle',
              symbolSize: 7,
              label: {
                show: true,
                fontSize: 11,
                fontWeight: 600,
                padding: [3, 6],
                borderRadius: 4,
                color: '#ffffff'
              },
              data: []
            }
          }
          if (drawdownInfo && drawdownInfo.peakDate) {
            const endDate = drawdownInfo.recoveryDate || chartData[chartData.length - 1][0]
            seriesData.markArea.data.push([{ xAxis: drawdownInfo.peakDate }, { xAxis: endDate }])
            const points = [
              {
                coord: [drawdownInfo.peakDate, drawdownInfo.peakValue],
                itemStyle: { color: p.warning },
                label: { show: false }
              },
              {
                coord: [drawdownInfo.valleyDate, drawdownInfo.valleyValue],
                itemStyle: { color: p.down },
                label: {
                  formatter: `最大回撤 -${drawdownInfo.val}%`,
                  backgroundColor: p.down,
                  position: 'bottom',
                  distance: 8
                }
              }
            ]
            if (drawdownInfo.recoveryDate) {
              points.push({
                coord: [drawdownInfo.recoveryDate, drawdownInfo.recoveryValue],
                itemStyle: { color: p.up },
                label: {
                  formatter: `${drawdownInfo.days}天修复`,
                  backgroundColor: p.up,
                  position: 'top',
                  distance: 8
                }
              })
            }
            seriesData.markPoint.data = points
          }
          option.series.push(seriesData)
          const values = chartData.map(pt => Number(pt[1]))
          Object.assign(option.yAxis, getNiceYAxis(values))
        }
      }

      return option
    }

    useEChart(chartEl, buildOption, [
      activeTab,
      selectedRange,
      () => props.netWorthTrend,
      () => props.reinvested,
      () => props.grandTotal
    ])

    return {
      chartEl,
      chartTabs,
      timeRanges,
      selectedRange,
      activeTab,
      signedFundChange,
      changeClass,
      periodRangeText,
      maxDrawdownInfo,
      comparisonInfo
    }
  }
}
</script>

<style scoped>
.chart-card {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.chart-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--border-subtle);
  flex-wrap: wrap;
  flex-shrink: 0;
}

.chart-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 18px 2px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.summary-stat {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
}

.legend-bar {
  width: 10px;
  height: 3px;
  border-radius: 2px;
  flex-shrink: 0;
}

.stat-label {
  color: var(--text-secondary);
}

.stat-val {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
}

.period-meta {
  font-size: 11.5px;
  color: var(--text-tertiary);
}

.chart-body {
  flex: 1;
  min-height: 0;
  padding: 4px 10px 12px;
}

.chart-el {
  width: 100%;
  height: 100%;
  min-height: 260px;
}
</style>
