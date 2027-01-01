<script setup>
import { computed, ref, watch } from 'vue'
import { getSeries } from '../../api'
import { useEChart, getChartPalette, baseTooltip, historyZoom } from '../../../../shared/chartTheme'
import TradeEvents from './TradeEvents.vue'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'

const props = defineProps({ code: String, refresh: Number })
const options = props.code
  ? [
      ['value', '估值分位'],
      ['quality', '资本回报'],
      ['dupont', '杜邦指标'],
      ['cash', '盈利质量'],
      ['margin', '融资融券'],
      ['pledge', '股权质押'],
      ['holders', '股东户数'],
      ['changes', '增减持'],
      ['unlock', '解禁'],
      ['bill', '龙虎榜'],
      ['block', '大宗交易'],
    ]
  : [
      ['total', '沪深300全收益'],
      ['300', '沪深300'],
      ['bond', '中证全债'],
      ['chip', '半导体产业'],
      ['tech', '信息技术'],
      ['health', '医药卫生'],
      ['consumer', '主要消费'],
      ['finance', '金融地产'],
      ['calendar', '交易日历'],
      ['fx', '历史汇率'],
      ['yield', '国债收益率'],
      ['lpr', 'LPR'],
      ['cpi', 'CPI'],
      ['ppi', 'PPI'],
      ['pmi', 'PMI'],
      ['credit', '社融增量'],
    ]
const group = ref(options[0][0])
const data = ref(null)
const error = ref('')
const retry = ref(0)
const plot = ref()
const selected = ref('')
const mode = ref('history')
const fmt = (n) => (n == null ? '—' : n.toLocaleString('zh-CN', { maximumFractionDigits: 4 }))
const selectable = computed(() => ['value', 'margin'].includes(group.value))
const notes = {
  margin: '按披露交易日展示，非实时数据。点击指标切换走势，融资净买入为融资买入额减去偿还额。',
  value: '分位取样本内不高于最新值的正值占比，含当日。点击指标切换曲线。',
  quality: '年度财报 · ROIC 为投入资本回报率，ROE 为加权净资产收益率。',
  dupont: '年报 · 结合「资本回报」的销售净利率查看。权益乘数与加权 ROE 的权益口径可能不同。',
  cash: '年报 · 经营现金流采用合并口径，利润采用归母口径。',
  yield: '中国国债到期收益率 · 可作为同期限无风险利率参考，不自动代入回测。',
  fx: '欧洲央行参考价 · 每单位外币折合人民币，美元按同日欧元报价交叉换算。',
  credit: '按统计月份列示，以来源最后更新月份为准。',
}
const items = computed(() => data.value?.items || [])
const dates = computed(() => [...new Set(items.value.flatMap((i) => i.points.map((p) => p[0])))].sort())
const months = computed(() => [...new Set(dates.value.map((day) => day.slice(0, 7)))].reverse())
const sessions = computed(() => dates.value.filter((d) => d.startsWith(selected.value)))
const offset = computed(() => (new Date(selected.value + '-01T00:00:00Z').getUTCDay() + 6) % 7)
const days = computed(() => {
  const [year, month] = selected.value.split('-').map(Number)
  return new Date(Date.UTC(year, month, 0)).getUTCDate()
})
const curve = computed(() => group.value === 'yield' && mode.value === 'curve')
watch(
  [group, () => props.code, () => props.refresh, retry],
  async (_, prev, cleanup) => {
    const controller = new AbortController()
    cleanup(() => controller.abort())
    data.value = null
    error.value = ''
    mode.value = 'history'
    try {
      const result = await getSeries(group.value, props.code, controller.signal)
      if (controller.signal.aborted) return
      data.value = result.data
      selected.value =
        group.value === 'calendar'
          ? months.value[0]
          : group.value === 'yield'
            ? dates.value.at(-1)
            : items.value[0]?.name
    } catch (err) {
      if (controller.signal.aborted) return
      error.value = '暂时无法获取数据'
    }
  },
  { immediate: true },
)

useEChart(
  plot,
  (dark) => {
    if (!items.value.length) return null
    const p = getChartPalette(dark)
    const x = curve.value ? items.value.map((i) => i.name) : dates.value
    const lines = curve.value
      ? [
          {
            name: selected.value,
            data: items.value.map((i) => [
              parseInt(i.name, 10),
              new Map(i.points).get(selected.value) ?? null,
            ]),
          },
        ]
      : items.value
          .filter((i) => !selectable.value || i.name === selected.value)
          .map((i) => {
            const map = new Map(i.points)
            return { name: i.name, data: x.map((d) => map.get(d) ?? null) }
          })
    return {
      animation: false,
      color: [p.primary, p.warning, p.down, p.secondary],
      tooltip: baseTooltip(
        dark,
        curve.value
          ? { trigger: 'item', formatter: ({ value }) => value[0] + ' 年 · ' + fmt(value[1]) + '%' }
          : { valueFormatter: (n) => fmt(n) + data.value.unit },
      ),
      grid: { top: 18, left: 16, right: 42, bottom: x.length > 8 ? 58 : 10, containLabel: true },
      xAxis: curve.value
        ? {
            type: 'value',
            min: 0,
            max: 30,
            interval: 5,
            axisLabel: { formatter: '{value} 年', color: p.textSecondary },
          }
        : { type: 'category', data: x, axisLabel: { color: p.textSecondary, hideOverlap: true } },
      yAxis: {
        type: 'value',
        scale: true,
        axisLabel: { color: p.textSecondary },
        splitLine: { lineStyle: { color: p.splitLine } },
      },
      dataZoom: historyZoom(x.length, dark, 8),
      series: lines.map((line) => ({
        ...line,
        type:
          ['credit', 'cash'].includes(group.value) ||
          (group.value === 'margin' && selected.value === '融资净买入')
            ? 'bar'
            : 'line',
        barMaxWidth: 24,
        symbolSize: curve.value ? 9 : 5,
        showSymbol: x.length < 24,
        lineStyle: { width: 2 },
        areaStyle: lines.length === 1 ? { opacity: 0.08 } : undefined,
      })),
    }
  },
  [items, selected, mode],
)
</script>

<template>
  <section class="ui-card series-panel">
    <header>
      <h3>{{ code ? '估值、经营与资金' : '基准与宏观' }}</h3>
      <span v-if="data && !data.events">{{ data.source }}</span>
      <span v-if="dates.length">{{ dates[0] }} 至 {{ dates.at(-1) }}</span>
      <SegmentedControl
        v-if="group === 'yield'"
        v-model="mode"
        aria-label="国债视图"
        :items="[
          { label: '历史走势', value: 'history' },
          { label: '期限曲线', value: 'curve' },
        ]"
      />
      <select v-if="curve || group === 'calendar'" v-model="selected" aria-label="观察日期">
        <option v-for="d in curve ? [...dates].reverse() : months" :key="d">{{ d }}</option>
      </select>
    </header>
    <nav>
      <button v-for="[key, label] in options" :key="key" :aria-pressed="group === key" @click="group = key">
        {{ label }}
      </button>
    </nav>
    <p v-if="error">{{ error }} <button @click="retry++">重试</button></p>
    <p v-else-if="!data">正在获取…</p>
    <TradeEvents v-else-if="data.events?.length" :key="group" :group="group" :events="data.events" />
    <p v-else-if="!items.length">该指标暂无可用记录</p>
    <template v-else-if="group === 'calendar'">
      <p>{{ selected }} · 已收录 {{ sessions.length }} 个交易日，蓝色标记交易日，灰色为休市或未覆盖。</p>
      <div class="days">
        <strong v-for="d in '一二三四五六日'" :key="d">{{ d }}</strong>
        <span
          v-for="n in days"
          :key="n"
          :style="{ gridColumn: n === 1 ? offset + 1 : undefined }"
          :class="{ open: sessions.some((d) => Number(d.slice(-2)) === n) }"
          >{{ n }}</span
        >
      </div>
    </template>
    <template v-else>
      <div class="metrics">
        <button
          v-for="(i, index) in items"
          :key="i.name"
          :disabled="!selectable"
          :aria-pressed="selectable ? selected === i.name : undefined"
          :class="{ chosen: selectable && selected === i.name }"
          @click="selected = i.name"
        >
          <span
            ><i
              :style="{
                background:
                  selectable || curve
                    ? 'var(--accent)'
                    : ['var(--accent)', '#d97706', 'var(--down)', '#64748b'][index],
              }"
            ></i
            >{{ i.name }}</span
          >
          <strong
            >{{ fmt(curve ? new Map(i.points).get(selected) : i.points.at(-1)[1]) }} {{ data.unit }}</strong
          >
          <span v-if="i.percentile != null">{{ i.percentile.toFixed(2) }}% 分位 · {{ i.sample }} 期</span>
          <span v-else>{{ curve ? selected : i.points.at(-1)[0] }}</span>
        </button>
      </div>
      <div ref="plot" class="plot" role="img" :aria-label="options.find((o) => o[0] === group)[1]"></div>
    </template>
    <p v-if="notes[group]">{{ notes[group] }}</p>
  </section>
</template>

<style scoped>
.series-panel {
  padding: 18px 20px;
  min-width: 0;
  font-size: 12px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}
header,
nav {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
h3 {
  font-size: 15px;
  color: var(--text-primary);
  margin-right: auto;
}
nav {
  margin: 14px 0;
  gap: 5px;
}
button,
select {
  font: inherit;
  color: inherit;
  background: var(--bg-subtle);
  border: 1px solid transparent;
  border-radius: 6px;
  padding: 6px 10px;
  cursor: pointer;
}
button:enabled:hover,
button[aria-pressed='true'],
.open,
.chosen {
  color: var(--accent);
  background: var(--accent-soft);
  border-color: var(--accent-border);
}
.metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(145px, 100%), 1fr));
  gap: 8px;
}
.metrics button {
  text-align: left;
  padding: 10px 12px;
  min-width: 0;
}
.metrics button:disabled {
  cursor: default;
  opacity: 1;
}
i {
  display: inline-block;
  width: 8px;
  height: 8px;
  margin-right: 6px;
  border-radius: 50%;
}
strong {
  display: block;
  font-size: 16px;
  color: var(--text-primary);
  margin: 4px 0;
}
.plot {
  height: 285px;
}
.days {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  text-align: center;
  gap: 5px;
  max-width: 680px;
  margin: 12px auto;
}
.days span {
  padding: 9px;
  border-radius: 6px;
  background-color: var(--bg-subtle);
  color: var(--text-muted);
}
.days .open {
  background: var(--accent-soft-strong);
  color: var(--accent);
  font-weight: 600;
}
p {
  margin: 8px 0;
}
@media (max-width: 500px) {
  .series-panel {
    padding: 12px;
  }
  .metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  strong {
    font-size: 14px;
  }
}
</style>
