<script setup>
import { computed, ref } from 'vue'
import VChart from 'vue-echarts'
import { useIsDark, getChartPalette } from '../../../../shared/chartTheme'
import StockPools from './StockPools.vue'
import OrderFlow from './OrderFlow.vue'

const props = defineProps({ board: { type: Object, required: true } })
const dark = useIsDark()
const latest = computed(() => props.board.items.at(-1))
const industry = ref('')
const maxIndustry = computed(() => Math.max(1, ...props.board.rotation.flatMap(r => r.counts)))
const rate = n => n == null ? '—' : (100 * n).toFixed(1) + '%'
const option = computed(() => {
  const palette = getChartPalette(dark.value)
  const days = props.board.items
  return {
    animation: false,
    color: [palette.up, palette.warning, palette.down, palette.primary],
    grid: { top: 37, left: 30, right: 45, bottom: 25 },
    legend: { top: 0, itemWidth: 13, itemHeight: 8, itemGap: 12, textStyle: { color: palette.textSecondary, fontSize: 11 } },
    tooltip: { trigger: 'axis', confine: true, axisPointer: { type: 'shadow' } },
    xAxis: { type: 'category', data: days.map(d => d.day.slice(5)), axisTick: { show: false },
      axisLabel: { color: palette.textSecondary, fontSize: 11 }, axisLine: { show: false } },
    yAxis: [
      { type: 'value', minInterval: 1, splitNumber: 4, axisLabel: { color: palette.textSecondary },
        splitLine: { lineStyle: { color: palette.border, type: 'dashed' } } },
      { type: 'value', min: 0, max: 100, interval: 25, splitLine: { show: false },
        axisLabel: { formatter: '{value}%', color: palette.textSecondary } }
    ],
    series: [
      ...Object.entries({ up: '涨停', broken: '炸板', down: '跌停' }).map(([key, name]) => ({
        name, type: 'bar', barMaxWidth: 19, barGap: '20%', itemStyle: { borderRadius: [3, 3, 0, 0] },
        data: days.map(day => day[key]), tooltip: { valueFormatter: n => n == null ? '—' : n + ' 家' }
      })),
      { type: 'line', name: '封板率', yAxisIndex: 1, symbolSize: 7, lineStyle: { width: 2.5 },
        data: days.map(day => day.seal_rate == null ? null : +(day.seal_rate * 100).toFixed(1)),
        tooltip: { valueFormatter: n => n == null ? '—' : n + '%' } }
    ]
  }
})
</script>

<template>
  <div class="pulse">
    <section class="ui-card">
      <header>
        <h3>市场情绪周期</h3><small>{{ latest.day }} · 近五个交易日</small>
        <span class="rate" title="涨停家数 ÷（涨停家数 + 炸板家数）">封板率 <b>{{ rate(latest.seal_rate) }}</b></span>
      </header>
      <VChart class="chart" :option="option" autoresize />
      <small v-if="board.items.some(d => [d.up, d.down, d.broken].includes(null))">部分股池未返回，缺失值不绘制。</small>
    </section>
    <section class="ui-card">
      <header><h3>行业轮动</h3><small>每日涨停家数 · 点击行业筛选</small></header>
      <div class="rotation">
        <div class="matrix dates"><span>行业</span><span v-for="d in board.items" :key="d.day">{{ d.day.slice(5) }}</span></div>
        <button class="matrix" v-for="row in board.rotation" :key="row.name"
          :aria-pressed="industry === row.name" @click="industry = industry === row.name ? '' : row.name">
          <span>{{ row.name }}</span>
          <span v-for="(n, i) in row.counts" :key="i"
            :style="n ? { background: 'color-mix(in srgb, var(--up) ' + (12 + 78 * Math.sqrt(n / maxIndustry)) + '%, var(--bg-surface))',
              color: n / maxIndustry > 0.42 && !dark ? 'white' : 'var(--text-primary)' } : {}">{{ n ?? '—' }}</span>
        </button>
        <small v-if="!board.rotation.length">暂无可用的涨停行业数据</small>
      </div>
    </section>
    <StockPools v-model:industry="industry" :pools="board.pools" />
    <OrderFlow :events="board.events" :missing="board.missing_events" />
  </div>
</template>

<style scoped>
.pulse { display: grid; grid-template-columns: minmax(0, 1.8fr) minmax(335px, 1fr); gap: 14px; font-variant-numeric: tabular-nums; }
.ui-card { padding: 15px 16px; }
header { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }
h3 { margin: 0; font-size: 15px; }
small, .rate { font-size: 12px; color: var(--text-secondary); }
.rate { margin-left: auto; }
.rate b { color: var(--accent); font-size: 16px; }
.chart, .rotation { height: 226px; }
.rotation { overflow: auto; scrollbar-width: thin; }
.matrix { display: grid; width: 100%; grid-template-columns: minmax(68px, 1.7fr) repeat(5, 1fr); align-items: center; gap: 3px; padding: 0 0 3px; background: var(--bg-surface); color: var(--text-secondary); border: 0; font-size: 12px; text-align: center; }
.dates { position: sticky; top: 0; z-index: 1; font-size: 11px; }
button.matrix { cursor: pointer; }
.matrix span { line-height: 25px; border-radius: 3px; }
.matrix span:first-child { text-align: left; white-space: nowrap; text-overflow: ellipsis; overflow: hidden; }
button.matrix span:not(:first-child) { background: var(--bg-subtle); }
.matrix:hover, .matrix[aria-pressed=true] { color: var(--accent); font-weight: 700; }
@media (max-width: 1000px) {
  .pulse { grid-template-columns: minmax(0,1fr); }
  .ui-card { padding: 12px; }
}
</style>
