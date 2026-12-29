<template>
  <section class="ui-card prices">
    <div class="row">
      <h3>行情走势</h3>
      <div class="tools">
        <SegmentedControl v-model="period" :items="periods" aria-label="行情周期" />
        <select v-if="!minute" v-model="adjust" aria-label="复权口径">
          <option value="qfq">前复权</option>
          <option value="none">不复权</option>
          <option v-if="domestic" value="hfq">后复权</option>
        </select>
        <SegmentedControl v-model="activeView" :items="minute ? minuteViews : views" aria-label="行情视图" />
      </div>
    </div>
    <DataStatus :resource="bars" />
    <template v-if="rows.length">
      <div v-if="minute" class="row ranges">
        <span>{{ rows[0].date }} · {{ rows.at(-1).time }}（交易所当地时间）</span>
        <span>{{ previous > 0 ? '较昨收' : '较首笔' }} <b :class="tone(change)">{{ pct(change) }}</b></span>
      </div>
      <div v-else class="row ranges">
        <div class="tools">
          <button
            v-for="(label, key) in ranges"
            :key="key"
            :aria-pressed="range === key"
            @click="range = key"
          >
            {{ label }}
          </button>
        </div>
        <span
          >较期初收盘 <b :class="tone(change)">{{ change > 0 ? '+' : '' }}{{ pct(change) }}</b></span
        >
      </div>
      <div
        v-show="activeView !== 'table'"
        ref="plot"
        class="price-plot"
        role="img"
        aria-label="涨跌幅与成交量，可切换明细查看各期数据"
      ></div>
      <div v-if="activeView === 'table'" class="scroll price-plot">
        <table v-if="minute" class="ui-data-table">
          <thead><tr><th>时间</th><th>价格</th><th>分钟成交量（{{ unit }}）</th></tr></thead>
          <tbody>
            <tr v-for="r in [...rows].reverse()" :key="r.time">
              <td>{{ r.time }}</td><td>{{ price(r.price) }}</td><td>{{ fmt(r.volume, 0) }}</td>
            </tr>
          </tbody>
        </table>
        <table v-else class="ui-data-table">
          <thead>
            <tr>
              <th>日期</th>
              <th>开盘</th>
              <th>最高</th>
              <th>最低</th>
              <th>收盘</th>
              <th>成交量（{{ unit }}）</th>
              <th>成交额</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in [...visible].reverse()" :key="r.date">
              <td>{{ day(r.date) }}</td>
              <td>{{ price(r.open) }}</td>
              <td>{{ price(r.high) }}</td>
              <td>{{ price(r.low) }}</td>
              <td :class="tone(r.close - r.open)">{{ price(r.close) }}</td>
              <td>{{ fmt(r.volume, 0) }}</td>
              <td>{{ compact(r.amount) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="row meta">
        <span v-if="minute">1 分钟 · 不复权 · 每分钟刷新，行情可能延迟</span>
        <span v-else>{{ day(visible[0].date) }} 至 {{ day(visible.at(-1).date) }} · {{ visible.length }} 期</span>
        <span
          >{{ source(bars.response.value.source) }} · {{ bars.response.value.currency }} 成交量（{{
            unit
          }}）</span
        >
      </div>
    </template>
  </section>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import { use } from 'echarts/core'
import { CandlestickChart } from 'echarts/charts'
import { useEChart, getChartPalette, baseTooltip } from '../../shared/chartTheme'
import SegmentedControl from '../../shared/components/SegmentedControl.vue'
import DataStatus from './DataStatus.vue'
import { choices, compact, fmt, mainland, pct, price, source, tone, useStockData } from './api'

use([CandlestickChart])
const props = defineProps({ code: String, refresh: Number, previous: Number })
const domestic = /^(?:(?:sh|sz|bj|hk)?\d{4,6})(?:\.(?:sh|ss|sz|bj|hk))?$/i.test(props.code)
const volumeTicks = new Intl.NumberFormat('zh-CN', { notation: 'compact', maximumFractionDigits: 1 })
const plot = ref()
const period = ref('daily')
const adjust = ref('qfq')
const view = ref('candle')
const range = ref('3m')
const minute = computed(() => period.value === 'intraday')
const minuteView = ref('line')
const activeView = computed({
  get: () => minute.value ? minuteView.value : view.value,
  set: (value) => { (minute.value ? minuteView : view).value = value }
})
const minuteViews = choices({ line: '折线', table: '明细' })
const periods = choices({ intraday: '分时', daily: '日K', weekly: '周K', monthly: '月K' })
const views = choices({ candle: '蜡烛', line: '折线', table: '明细' })
const ranges = { '1m': '1月', '3m': '3月', '6m': '6月', '1y': '1年', all: '全部' }
const bars = useStockData(props, () => minute.value ? 'intraday' : 'kline',
  () => minute.value ? {} : { period: period.value, adjust: adjust.value })
watch(minute, (enabled, _, cleanup) => {
  if (!enabled) return
  const update = () => {
    if (!document.hidden && !bars.pending.value) bars.retry()
  }
  const timer = setInterval(update, 60000)
  document.addEventListener('visibilitychange', update)
  cleanup(() => {
    clearInterval(timer)
    document.removeEventListener('visibilitychange', update)
  })
})
const rows = computed(() => bars.response.value?.data || [])
const unit = computed(() => (mainland(bars.response.value?.symbol) ? '手' : '股'))
const day = (d) => d.slice(0, 4) + '-' + d.slice(4, 6) + '-' + d.slice(6)
const visible = computed(() => {
  if (minute.value || range.value === 'all' || !rows.value.length) return rows.value
  const end = new Date(day(rows.value.at(-1).date))
  const date = end.getUTCDate()
  end.setUTCMonth(end.getUTCMonth() - { '1m': 1, '3m': 3, '6m': 6, '1y': 12 }[range.value], 1)
  const days = new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth() + 1, 0)).getUTCDate()
  end.setUTCDate(Math.min(date, days))
  const start = end.toISOString().slice(0, 10)
  return rows.value.filter((r) => day(r.date) >= start)
})
const baseline = computed(() => minute.value
  ? (props.previous > 0 ? props.previous : visible.value[0]?.price)
  : visible.value[0]?.close)
const relative = value => baseline.value > 0 && value != null ? (value / baseline.value - 1) * 100 : null
const change = computed(() => relative(visible.value.at(-1)?.[minute.value ? 'price' : 'close']))
useEChart(
  plot,
  (dark) => {
    const p = getChartPalette(dark)
    const data = visible.value
    if (!data.length) return null
    const intraday = minute.value
    const dates = data.map((r) => intraday ? r.time : day(r.date))
    const volumeColor = (row, i) => {
      if (!intraday) return row.close >= row.open ? p.up : p.down
      if (!i || row.price === data[i - 1].price) return p.textSecondary
      return row.price > data[i - 1].price ? p.up : p.down
    }
    // Anchor both panels to the bottom so resizing preserves the gap between tick labels.
    const volumeGrid = { height: 60, bottom: 28 }
    const grids = [
      { top: 12, bottom: volumeGrid.height + volumeGrid.bottom + 36 },
      volumeGrid
    ]
    return {
      animation: false,
      grid: grids.map((g) => ({ ...g, left: 65, right: 14 })),
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      xAxis: grids.map((_, i) => ({
        type: 'category',
        data: dates,
        gridIndex: i,
        axisTick: { show: false },
        axisLine: { onZero: false, lineStyle: { color: p.axisLine } },
        axisLabel: { show: !!i, color: p.textSecondary, hideOverlap: true, formatter: (d) => intraday ? d : d.slice(2) }
      })),
      yAxis: grids.map((_, i) => ({
        type: 'value',
        scale: !i,
        gridIndex: i,
        splitNumber: i ? 2 : 5,
        minInterval: i ? 1 : 0,
        axisLabel: {
          color: p.textSecondary,
          hideOverlap: true,
          formatter: i ? volumeTicks.format : pct
        },
        splitLine: { lineStyle: { color: p.splitLine, type: 'dashed' } }
      })),
      tooltip: baseTooltip(dark, {
        formatter: (items) => {
          const r = data[items[0].dataIndex]
          if (intraday) return [
            r.date + ' ' + r.time,
            '涨跌幅  ' + pct(relative(r.price)),
            '价格  ' + price(r.price),
            '分钟成交量  ' + compact(r.volume) + unit.value
          ].join('<br>')
          return [
            day(r.date),
            '区间涨跌  ' + pct(relative(r.close)),
            '开盘  ' + price(r.open),
            '收盘  ' + price(r.close),
            '最高  ' + price(r.high),
            '最低  ' + price(r.low),
            '成交量  ' + compact(r.volume) + unit.value
          ].join('<br>')
        }
      }),
      series: [
        activeView.value === 'line'
          ? {
              type: 'line',
              showSymbol: data.length === 1,
              data: data.map((r) => relative(intraday ? r.price : r.close)),
              lineStyle: { color: p.primary },
              areaStyle: { color: p.primaryArea }
            }
          : {
              type: 'candlestick',
              data: data.map((r) => [r.open, r.close, r.low, r.high].map(relative)),
              itemStyle: { color: p.up, color0: p.down, borderColor: p.up, borderColor0: p.down }
            },
        {
          type: 'bar',
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: data.map((r, i) => ({
            value: r.volume,
            itemStyle: { color: volumeColor(r, i), opacity: 0.65 }
          }))
        }
      ]
    }
  },
  [visible, activeView, baseline]
)
</script>
