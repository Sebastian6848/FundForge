<template>
  <section class="ui-card trends">
    <header>
      <h2>{{ commodities ? '大宗商品期货' : '市场成交' }}</h2>
      <SegmentedControl v-model="group" :items="groups" :aria-label="commodities ? '商品类别' : '成交市场'" />
      <SegmentedControl
        v-model="period"
        :items="periods"
        :aria-label="commodities ? '商品周期' : '成交周期'"
      />
    </header>
    <div v-if="active" class="body">
      <div class="plot">
        <div class="stats">
          <div>
            <small>{{ active.name }} · {{ active.unit }}</small>
            <strong>{{ format(active.latest) }}</strong>
          </div>
          <div>
            <small>{{ commodities ? '区间涨跌' : '区间日均' }}</small>
            <b v-if="commodities" :class="direction(change)">{{ signed(change) }}%</b>
            <b v-else>{{ format(values.reduce((a, b) => a + b, 0) / values.length) }}</b>
          </div>
          <div>
            <small>区间最高</small><b>{{ format(Math.max(...values)) }}</b>
          </div>
          <div>
            <small>区间最低</small><b>{{ format(Math.min(...values)) }}</b>
          </div>
        </div>
        <VChart :option="option" class="history" autoresize />
      </div>
      <div class="instruments">
        <div class="line">
          <span>{{ commodities ? '品种' : '市场' }}</span><span>区间走势</span><span>最新</span
          ><span>较前日</span>
        </div>
        <button
          v-for="row in rows"
          :key="row.code"
          class="line"
          :aria-pressed="active.code === row.code"
          @click="code = row.code"
        >
          <span
            >{{ row.name }}<small>{{ row.date.slice(5) }} {{ row.stale ? '缓存' : '' }}</small></span
          >
          <Sparkline
            v-if="row.points.length > 1"
            :points="row.points.map((p, i) => [i, p[1]])"
            :class="direction(row.trend)"
          /><span v-else>—</span>
          <span
            >{{ format(row.latest) }}<small>{{ row.unit }}</small></span
          >
          <b :class="direction(row.pct)">{{ row.pct == null ? '—' : signed(row.pct) + '%' }}</b>
        </button>
      </div>
    </div>
    <p v-else class="placeholder">{{ loading ? '正在加载历史数据…' : '暂无历史数据' }}</p>
    <footer v-if="failed || result?.missing?.length">
      {{ result?.missing?.join('、') || '历史数据' }}更新失败
      <button class="ui-btn" @click="refresh">重试</button>
    </footer>
    <footer v-if="active">
      {{ result.source }} · {{ active.points[0][0] }} 至 {{ active.date }} · {{ values.length }} 个交易日 ·
      {{ note }}
    </footer>
  </section>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import VChart from 'vue-echarts'
import { marketAPI } from '../../api'
import { useFeed, direction, signed } from './feed'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'
import { getChartPalette, useIsDark } from '../../../../shared/chartTheme'
import Sparkline from './Sparkline.vue'

const props = defineProps({ commodities: Boolean, international: Boolean })
const groups = props.commodities
  ? [
      { value: 'metals', label: '金属' },
      { value: 'energy', label: '能源' },
      { value: 'crops', label: '农产品' }
    ]
  : [
      { value: 'cn', label: 'A 股成交额' },
      { value: 'indices', label: '海外指数成交量' }
    ]
const group = ref(groups[0].value)
const period = ref('20')
const code = ref('')
const periods = computed(() => [
  ...['7', '20', '60'].map((value) => ({ value, label: value + ' 日' })),
  ...(group.value === 'cn' ? [] : [{ value: 'year', label: '近一年' }])
])
watch(group, () => {
  code.value = ''
  if (group.value === 'cn' && period.value === 'year') period.value = '60'
})
const note = computed(() =>
  props.commodities
    ? '期货日线，换月可能产生跳空'
    : group.value === 'cn'
      ? '沪深北股票成交额'
      : '指数成交量，非全市场成交量'
)
const { result, loading, failed, refresh } = useFeed(() => marketAPI.trends(group.value), 300000, group)
const rows = computed(() =>
  (result.value?.data || []).map((row) => {
    const factor = group.value === 'indices' ? 1e8 : 1
    const points = row.points
      .slice(period.value === 'year' ? 0 : -Number(period.value))
      .map(([date, v]) => [date, v / factor])
    const [date, latest] = points.at(-1)
    const prev = points.at(-2)?.[1]
    return {
      ...row,
      unit: factor === 1 ? row.unit : '亿股',
      points,
      date,
      latest,
      trend: latest - points[0][1],
      pct: prev ? (latest / prev - 1) * 100 : null
    }
  })
)
const active = computed(() => rows.value.find((r) => r.code === code.value) || rows.value[0])
const values = computed(() => active.value.points.map((p) => p[1]))
const change = computed(() => (active.value.latest / values.value[0] - 1) * 100)
const format = (n) =>
  n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: props.commodities ? 3 : 2 })
const dark = useIsDark()
const option = computed(() => {
  const p = getChartPalette(dark.value)
  const line = props.commodities
  const trend = props.international ? -active.value.trend : active.value.trend
  const color = line ? (trend > 0 ? p.up : trend < 0 ? p.down : p.textSecondary) : p.primaryLight
  return {
    animation: false,
    grid: { top: 14, left: 10, right: 24, bottom: 6, containLabel: true },
    tooltip: {
      trigger: 'axis',
      confine: true,
      renderMode: 'richText',
      axisPointer: { type: line ? 'line' : 'shadow' },
      backgroundColor: p.tooltipBg,
      textStyle: { color: p.textPrimary },
      formatter: ([point]) => {
        const series = group.value === 'cn' ? rows.value : [active.value]
        const details = series.map(
          (row) => row.name + '  ' + format(row.points[point.dataIndex][1]) + ' ' + row.unit
        )
        return [point.name, ...details].join('\n')
      }
    },
    xAxis: {
      type: 'category',
      boundaryGap: !line,
      data: active.value.points.map((d) => d[0]),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { hideOverlap: true, color: p.textSecondary, formatter: (v) => v.slice(5) }
    },
    yAxis: {
      type: 'value',
      scale: line,
      splitNumber: 4,
      axisLabel: { color: p.textSecondary },
      splitLine: { lineStyle: { color: p.splitLine, type: 'dashed' } }
    },
    series: [
      {
        type: line ? 'line' : 'bar',
        data: values.value,
        color,
        showSymbol: false,
        areaStyle: line ? { opacity: 0.09 } : undefined,
        barMaxWidth: 30,
        itemStyle: { borderRadius: [3, 3, 0, 0] },
        emphasis: { itemStyle: { color: line ? color : p.primary } }
      }
    ]
  }
})
</script>
<style scoped>
header > :last-child {
  margin-left: auto;
}
.body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(340px, 38%);
  margin: 0 16px;
  align-items: start;
}
.stats {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 24px 8px 4px;
}
.stats div {
  display: grid;
  gap: 6px;
}
small,
div.line {
  font: 11px var(--font-sans);
  color: var(--text-secondary);
}
small {
  display: block;
}
.stats strong {
  font-size: 21px;
}
.stats b {
  font-size: 14px;
}
.history {
  height: 202px;
  width: 100%;
}
.instruments {
  border-left: 1px solid var(--border-default);
  padding-left: 12px;
}
.line {
  display: grid;
  grid-template-columns: 1.2fr 0.8fr 1.2fr 1fr;
  align-items: center;
  text-align: right;
  gap: 5px;
  padding: 6px 8px;
}
.line > :first-child {
  text-align: left;
}
.line > :nth-child(2) {
  text-align: center;
}
button.line {
  width: 100%;
  font: 500 12px var(--font-num);
  border: 0;
  border-top: 1px solid var(--border-subtle);
  background: transparent;
  color: var(--text-primary);
  cursor: pointer;
  min-height: 48px;
}
button.line small {
  margin-top: 3px;
  font-size: 10px;
}
.line svg {
  width: 100%;
  height: 25px;
}
button.line:hover {
  background: var(--bg-subtle);
}
button.line[aria-pressed='true'] {
  background: var(--bg-active);
  box-shadow: inset 3px 0 var(--accent);
}
.placeholder {
  min-height: 260px;
}
@container (max-width:800px) {
  .body {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .instruments {
    border: 0;
    padding: 0;
  }
  .stats {
    padding-right: 0;
  }
}
@container (max-width:540px) {
  header > :last-child {
    margin-left: 0;
  }
  .stats {
    display: grid;
    grid-template-columns: 1.2fr 1fr;
  }
  .stats strong {
    font-size: 17px;
  }
  .line {
    padding: 6px 4px;
    grid-template-columns: 1.2fr 0.5fr 1.3fr 1fr;
  }
  .body {
    margin: 0 10px;
  }
}
@container (max-width:350px) {
  .line > :nth-child(2) {
    display: none;
  }
  .line {
    grid-template-columns: 1.2fr 1.3fr 1fr;
  }
}
</style>
