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
      <div v-if="!minute" class="row ranges">
        <div class="tools">
          <button v-for="(_,key) in studies" :key="key" :aria-pressed="study===key" @click="study=key">{{ key }}</button>
        </div>
        <small v-if="study!=='成交量'">{{ studies[study].join(' / ') }} · {{ study==='布林带'?'20 期 ± 2σ':study==='MACD'?'12 / 26 / 9':'按所选 K 线周期' }}</small>
      </div>
      <div
        v-show="activeView !== 'table'"
        ref="plot"
        class="price-plot"
        role="img"
        aria-label="涨跌幅与成交量，可切换明细查看各期数据"
      ></div>
      <DetailTable v-if="activeView==='table'" :key="period+adjust" :title="minute?'分时明细':'K 线明细'"
        :rows="detailRows" :columns="columns" primary="volume" :priority="['close','price','change','volume',...studies[study]]" />
      <div v-if="activeView !== 'table'" class="row meta">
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
import DetailTable from '../../shared/tables/DetailTable.vue'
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
const study = ref('成交量')
const studies = { 成交量:[], MA:['MA5','MA10','MA20'], 布林带:['UPPER','MA20','LOWER'], MACD:['DIF','DEA','MACD'], RSI:['RSI14'], ATR:['ATR14'] }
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
  () => minute.value ? {} : { period: period.value, adjust: adjust.value, technical:1 })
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
const emit = defineEmits(['daily'])
watch(bars.response, result => emit('daily', result?.period === 'daily' ? result : null))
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
const columns = computed(() => {
  const volume = ['volume','成交量 / '+unit.value,n=>fmt(n,0)]
  if (minute.value) return [['time','时间'],['price','价格',price],['change',props.previous>0?'较昨收':'较首笔','heat'],volume]
  return [['date','日期'],['close','收盘',price],['change','较期初','heat'],['open','开盘',price],
    ['high','最高',price],['low','最低',price],volume,['amount','成交额',compact],
    ...studies[study.value].map(k=>[k,k,price])]
})
const detailRows = computed(()=>visible.value.map(row=>({
  ...row,...row.indicators,date:minute.value?row.date:day(row.date),
  change:relative(minute.value?row.price:row.close)
})))
const change = computed(() => relative(visible.value.at(-1)?.[minute.value ? 'price' : 'close']))
useEChart(
  plot,
  (dark) => {
    const p = getChartPalette(dark)
    const data = visible.value
    if (!data.length) return null
    const intraday = minute.value
    const dates = data.map((r) => intraday ? r.time : day(r.date))
    const overlay = ['MA','布林带'].includes(study.value)
    const keys = intraday ? [] : studies[study.value]
    const volume = !keys.length || overlay
    const colors = [p.primary,p.warning,p.secondary]
    const volumeColor = (row, i) => {
      if (!intraday) return row.close >= row.open ? p.up : p.down
      if (!i || row.price === data[i - 1].price) return p.textSecondary
      return row.price > data[i - 1].price ? p.up : p.down
    }
    // Anchor both panels to the bottom so resizing preserves the gap between tick labels.
    const volumeGrid = { height: volume ? 60 : 90, bottom: 28 }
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
        scale: !i || !volume,
        gridIndex: i,
        splitNumber: i ? 2 : 5,
        minInterval: i && volume ? 1 : 0,
        axisLabel: {
          color: p.textSecondary,
          hideOverlap: true,
          formatter: i ? (volume ? volumeTicks.format : price) : pct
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
            '成交量  ' + compact(r.volume) + unit.value,
            ...keys.map((k,i) => '<span style="color:' + colors[i] + '">●</span> ' + k + ' ' + price(r.indicators?.[k]))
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
        ...keys.map((name,i) => ({
          name, type:name==='MACD'?'bar':'line', showSymbol:false, color:colors[i],
          xAxisIndex:overlay?0:1, yAxisIndex:overlay?0:1,
          data:data.map(row => overlay ? relative(row.indicators?.[name]) : row.indicators?.[name] ?? null)
        })),
        ...(volume ? [{
          type: 'bar',
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: data.map((r, i) => ({
            value: r.volume,
            itemStyle: { color: volumeColor(r, i), opacity: 0.65 }
          }))
        }] : [])
      ]
    }
  },
  [visible, activeView, baseline, study]
)
</script>
