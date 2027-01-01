<template>
  <section v-if="active" class="ui-card calendar">
    <header>
      <h3>月度涨跌 <small>单位 %</small></h3>
      <span>{{ basis }} · 截至 {{ latest.days.at(-1).date }}</span>
      <SegmentedControl v-if="years.length > 3" v-model="limit" :items="ranges" aria-label="展示年份" />
    </header>
    <div class="layout">
      <div class="scrollable">
        <div class="matrix">
          <strong>年份</strong>
          <span v-for="n in 12" :key="n">{{ n }}月</span>
          <template v-for="row in visible" :key="row.year">
            <strong>{{ row.year }}</strong>
            <template v-for="(item,i) in row.cells" :key="i">
              <button v-if="item" :style="shade(item.change)" :aria-pressed="item === active"
                :aria-label="row.year + '年' + (i+1) + '月 ' + signed(item.change) + '%'"
                @click="selection = item.index">{{ signed(item.change) }}</button>
              <span v-else class="blank">—</span>
            </template>
          </template>
        </div>
      </div>
      <div class="detail">
        <header>
          <strong>{{ active.year }} 年 {{ active.month }} 月</strong>
          <b :style="shade(active.change)">{{ signed(active.change) }}%</b>
        </header>
        <div ref="plot" class="plot" role="img" aria-label="月内累计涨跌幅"></div>
        <small>{{ active.base.date }} 至 {{ active.days.at(-1).date }}</small>
      </div>
    </div>
    <small>点选月份查看走势 · 相对上月最后一条记录，最新月统计至数据截止日，缺少相邻月份时留空。</small>
  </section>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import SegmentedControl from '../components/SegmentedControl.vue'
import { useEChart, baseTooltip, getChartPalette } from '../chartTheme'
import { monthlyChanges } from './months'

const props = defineProps({ points: Array, basis: String })
const plot = ref()
const selection = ref(null)
const limit = ref('5')
const ranges = ['3','5','全部'].map(value => ({ value, label: value === '全部' ? value : '近' + value + '年' }))
const months = computed(() => monthlyChanges(props.points))
const latest = computed(() => [...months.value.values()].at(-1))
const years = computed(() => [...new Set([...months.value.values()].map(item => item.year))].reverse())
const visible = computed(() => years.value.filter(year => limit.value === '全部' || year > latest.value.year - Number(limit.value))
  .map(year => ({ year, cells: Array.from({ length: 12 }, (_,i) => months.value.get(year*12+i+1)) })))
watch(limit, () => { selection.value = null })
const active = computed(() => months.value.get(selection.value) || latest.value)
const signed = n => (n > 0 ? '+' : '') + n.toFixed(2)
function shade(n) {
  const color = n > 0 ? 'var(--up)' : n < 0 ? 'var(--down)' : 'var(--text-secondary)'
  return { color, background: 'color-mix(in srgb, ' + color + ' ' + Math.min(28, 5 + Math.abs(n)*1.5) + '%, var(--bg-surface))' }
}
useEChart(plot, dark => {
  if (!active.value) return null
  const { days, base, change } = active.value
  const p = getChartPalette(dark)
  return {
    animation: false,
    grid: { top: 12, bottom: 8, left: 2, right: 8, containLabel: true },
    tooltip: baseTooltip(dark, { confine: true, valueFormatter: n => signed(n) + '%' }),
    xAxis: { type: 'category', data: days.map(d => d.date), show: false, boundaryGap: false },
    yAxis: { type: 'value', splitNumber: 3, axisLabel: { color: p.textSecondary, formatter: '{value}%', fontSize: 10 },
      splitLine: { lineStyle: { color: p.splitLine } } },
    series: [{ type: 'line', name: '月内涨跌', showSymbol: false, color: change >= 0 ? p.up : p.down,
      areaStyle: { opacity: 0.09 }, data: days.map(d => (d.value / base.value - 1)*100) }]
  }
}, [active])
</script>
<style scoped>
.calendar { padding: 18px 20px; min-width: 0; font-size: 12px; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
header { display:flex; align-items:center; gap:12px; flex-wrap:wrap }
h3, strong { color:var(--text-primary) }
h3 { font-size:15px }
small { font-size:12px; font-weight:400; color:var(--text-secondary) }
header > span { margin-right:auto }
.layout { display:grid; grid-template-columns:minmax(0,1fr) 24%; gap:20px; margin:14px 0; align-items:center }
.scrollable { overflow:auto; max-height:280px }
.matrix { display:grid; grid-template-columns:46px repeat(12, minmax(51px,1fr)); gap:4px; text-align:center; align-items:center; padding:3px }
.matrix > :nth-child(-n+13) { position:sticky; top:0; background:var(--bg-surface); z-index:1; padding:5px 0 }
.matrix strong { position:sticky; left:0; background:var(--bg-surface); line-height:30px }
.matrix strong:first-child { z-index:2 }
button,.blank,b { font: 600 12px/30px var(--font-num); border:0; border-radius:5px; padding:0; }
button { cursor:pointer }
button:hover,button[aria-pressed=true] { outline:2px solid var(--accent); outline-offset:0 }
.blank { background:var(--bg-subtle); color:var(--text-muted) }
.detail { min-width:0; background:var(--bg-subtle); border-radius:10px; padding:10px 12px }
.detail header { justify-content:space-between }
b { padding:0 7px; line-height:22px }
.plot { height:114px }
@media(max-width:1100px) { .layout { grid-template-columns:minmax(0,1fr); gap:10px } }
</style>
