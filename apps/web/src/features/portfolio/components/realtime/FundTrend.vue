<template>
  <div class="c-chart">
    <svg v-if="chart.points.length > 1" viewBox="0 0 110 64" preserveAspectRatio="none" class="c-svg">
      <line class="c-axis" x1="20" y1="28" x2="106" y2="28"></line>
      <line class="c-axis" x1="20" y1="4" x2="20" y2="28"></line>
      <line
        v-for="tick in chart.yTicks"
        :key="`grid-${fund.code}-${tick.y}`"
        class="c-grid"
        x1="20"
        :y1="tick.y"
        x2="106"
        :y2="tick.y"
      ></line>
      <path
        class="c-fill"
        :class="chart.trendUp ? 'up' : 'down'"
        :d="getSparklineFill(chart.points, 48)"
      ></path>
      <path
        class="c-line"
        :class="chart.trendUp ? 'up' : 'down'"
        :d="getSparklinePath(chart.points)"
      ></path>
      <text
        v-for="tick in chart.yTicks"
        :key="`y-${fund.code}-${tick.y}`"
        class="c-y-label"
        x="18"
        :y="tick.y + 1"
        text-anchor="end"
      >{{ tick.label }}</text>
      <text
        v-for="tick in chart.xTicks"
        :key="`x-${fund.code}-${tick.x}`"
        class="c-x-label"
        :x="tick.x"
        y="55"
        text-anchor="middle"
      >{{ tick.label }}</text>
    </svg>
    <div v-else class="spark-empty">近3个月暂无走势数据</div>
  </div>
</template>

<script setup>
import { tradingDate } from '../../../../shared/dates.js'
import { computed } from 'vue'
import { getFundTrendSeries } from './quotes.js'

const props = defineProps({ fund: { type: Object, required: true } })
const getSparklinePath = (points) => {
  if (!points || points.length < 2) return ''
  return points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(' ')
}

const getSparklineFill = (points, baseY = 30) => {
  if (!points || points.length < 2) return ''
  const line = getSparklinePath(points)
  const firstX = points[0].x.toFixed(2)
  const lastX = points[points.length - 1].x.toFixed(2)
  return `${line} L${lastX},${baseY} L${firstX},${baseY} Z`
}
const getFundMiniChart3m = (fund) => {
  const trend = getFundTrendSeries(fund)
  if (!trend.length) {
    return { points: [], yTicks: [], xTicks: [], trendUp: false }
  }

  const cutoff = new Date()
  cutoff.setMonth(cutoff.getMonth() - 3)
  const cutoffText = tradingDate(cutoff)
  let series = trend.filter(p => p.date >= cutoffText)
  if (series.length < 2) series = trend.slice(-24)
  if (series.length < 2) {
    return { points: [], yTicks: [], xTicks: [], trendUp: false }
  }

  const startNav = series[0].nav || 1
  const pctSeries = series.map(p => ({
    date: p.date,
    pct: ((p.nav - startNav) / startNav) * 100
  }))

  const rawMin = Math.min(...pctSeries.map(p => p.pct))
  const rawMax = Math.max(...pctSeries.map(p => p.pct))
  const pad = Math.max((rawMax - rawMin) * 0.12, 0.25)
  const min = rawMin - pad
  const max = rawMax + pad
  const span = max - min || 1

  const plotLeft = 20
  const plotRight = 106
  const plotTop = 5
  const plotBottom = 48
  const plotW = plotRight - plotLeft
  const plotH = plotBottom - plotTop

  const points = pctSeries.map((p, i) => ({
    x: plotLeft + (i / (pctSeries.length - 1 || 1)) * plotW,
    y: plotBottom - ((p.pct - min) / span) * plotH
  }))

  const yTickCount = 5
  const yTicks = Array.from({ length: yTickCount }, (_, i) => {
    const ratio = i / (yTickCount - 1)
    const y = plotBottom - ratio * plotH
    const val = min + ratio * span
    return {
      y,
      label: `${val.toFixed(2)}%`
    }
  })

  const xTickCount = 6
  const xTicks = Array.from({ length: xTickCount }, (_, i) => {
    const idx = Math.min(
      pctSeries.length - 1,
      Math.round((i / (xTickCount - 1 || 1)) * (pctSeries.length - 1))
    )
    return {
      x: points[idx].x,
      label: pctSeries[idx].date.slice(5)
    }
  })

  const trendUp = pctSeries[pctSeries.length - 1].pct >= pctSeries[0].pct
  return { points, yTicks, xTicks, trendUp }
}
const chart = computed(() => getFundMiniChart3m(props.fund))
</script>

<style scoped>
.c-chart {
  height: 120px;
  margin-top: 8px;
  margin-bottom: 8px;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-md);
  background: var(--bg-subtle);
  overflow: hidden;
  padding: 4px 6px;
}
.c-svg { width: 100%; height: 100%; }
.c-axis { stroke: var(--border-default); stroke-width: 0.5; shape-rendering: crispEdges; }
.c-grid { stroke: var(--border-subtle); stroke-width: 0.5; shape-rendering: crispEdges; }
.c-fill { fill: var(--accent-soft); }
.c-fill.up { fill: var(--up-soft); }
.c-fill.down { fill: var(--down-soft); }
.c-line { fill: none; stroke: var(--accent); stroke-width: 1; shape-rendering: geometricPrecision; }
.c-line.up { stroke: var(--up); }
.c-line.down { stroke: var(--down); }
.c-y-label { fill: var(--text-tertiary); font-size: 3.1px; }
.c-x-label { fill: var(--text-tertiary); font-size: 2.9px; }
.spark-empty { height: 100%; display: flex; align-items: center; justify-content: center; color: var(--text-tertiary); font-size: 12px; }
</style>
