<script setup>
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { useWorkspace } from '../../../app/workspace'
import { useWatchlist } from '../../watchlist/store'
import { fundAPI } from '../../funds/api'
import PeerDisclosures from './PeerDisclosures.vue'
import FundSearch from '../../funds/components/FundSearch.vue'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'
import { baseAxisLabel, baseSplitLine, baseTooltip, useEChart } from '../../../shared/chartTheme'

defineProps({ categories: Object, rows: Array, pending: Boolean, failed: Boolean, rankingPeriod: String })
defineEmits(['retry'])
const category = defineModel('category')
const workspace = useWorkspace()
const watchlist = useWatchlist()
const funds = computed(() => workspace.compareFunds)
const codes = computed(() => funds.value.map(f => f.code))
const colors = ['#3675ef', '#e59032', '#0ca89a', '#9565dd', '#d85487']
const notice = ref('')
const checking = ref(false)
const validation = new AbortController()
onMounted(() => watchlist.loadWatchlist())
onUnmounted(() => validation.abort())

async function add(code, name) {
  if (checking.value || !code) return
  if (codes.value.includes(code)) {
    notice.value = '这只基金已在对比中'
    return
  }
  checking.value = true
  notice.value = ''
  try {
    const { data } = await fundAPI.comparePeers([...codes.value, code], { validate: true, signal: validation.signal })
    if (validation.signal.aborted) return
    workspace.handleAddToCompare({ code, name, group: data.group, category: data.category })
    category.value = data.category
  } catch (error) {
    notice.value = error.response?.data?.error || '类型核验失败，请稍后重试'
  } finally {
    checking.value = false
  }
}
function pick(event) {
  const select = event.target
  add(select.value, select.selectedOptions[0].dataset.name)
  select.value = ''
}
function remove(code) {
  notice.value = ''
  if (code) workspace.handleRemoveFromCompare(code)
  else workspace.handleClearCompare()
}

const section = ref('returns')
const sections = [
  ['returns', '收益与风险'], ['fees', '规模与费率'], ['positions', '行业与重仓'], ['overlap', '持仓重合度']
]
const period = ref('1y')
const ranges = ['1m', '3m', '6m', '1y', '3y'].map((value, i) => ({
  value, label: ['近1月', '近3月', '近6月', '近1年', '近3年'][i]
}))
const mode = ref('gains')
const views = [{ value: 'gains', label: '净值涨跌' }, { value: 'drawdowns', label: '回撤走势' }]
const report = shallowRef(null)
const error = ref('')
const loading = ref(false)
const retry = ref(0)
watch([codes, period, retry], async ([list], _, cleanup) => {
  report.value = null
  error.value = ''
  loading.value = list.length >= 2
  if (!loading.value) return
  const controller = new AbortController()
  cleanup(() => controller.abort())
  const { signal } = controller
  try {
    const { data } = await fundAPI.comparePeers(list, { period: period.value, signal })
    if (!signal.aborted) report.value = data
  } catch (err) {
    if (!signal.aborted) error.value = err.response?.data?.error || '净值加载失败'
  } finally {
    if (!signal.aborted) loading.value = false
  }
}, { immediate: true })

const pct = value => (value > 0 ? '+' : '') + value.toFixed(2) + '%'
const lines = computed(() => (report.value?.series || []).map((item, i) => ({
  ...item, color: colors[i], name: funds.value[i].name
})))
const chart = ref(null)
useEChart(chart, dark => {
  if (!report.value) return null
  return {
    grid: { left: 6, right: 16, top: 18, bottom: 6, containLabel: true },
    tooltip: baseTooltip(dark, { valueFormatter: pct, renderMode: 'richText' }),
    xAxis: { type: 'category', boundaryGap: false, data: report.value.dates,
      axisLabel: baseAxisLabel(dark, { hideOverlap: true }), axisTick: { show: false } },
    yAxis: { type: 'value', axisLabel: baseAxisLabel(dark, { formatter: '{value}%' }), splitLine: baseSplitLine(dark) },
    series: lines.value.map(f => ({
      type: 'line', name: f.name, data: f[mode.value], showSymbol: false,
      color: f.color, lineStyle: { width: 2.2 }, emphasis: { focus: 'series' }
    }))
  }
}, [report, mode])
const panels = computed(() => [
  ['gain', '区间净值涨跌', '以共同首日净值为基准'],
  ['drawdown', '最大回撤', '从区间内高点到随后低点的最大跌幅'],
  ['underwater', '距区间高点', '截至最后一个共同净值日'],
  ['volatility', '年化波动率', '衡量净值上下波动的幅度'],
  ['downside', '年化下行波动率', '以零为目标，衡量负收益的波动幅度'],
  ['sharpe', '夏普比率', '每单位波动对应的年化超额收益']
].map(([key, title, hint]) => {
  const signed = ['gain', 'drawdown', 'underwater'].includes(key)
  const sorted = [...lines.value].sort((a, b) => (b[key] ?? -Infinity) - (a[key] ?? -Infinity))
  const max = Math.max(0, ...sorted.map(f => f[key]))
  const min = Math.min(0, ...sorted.map(f => f[key]))
  const span = max - min || 1
  const zero = -min / span * 100
  return { key, title, hint, signed, zero, items: sorted.map(f => ({
    ...f, value: f[key],
    label: f[key] == null ? '—' : signed ? pct(f[key]) : f[key].toFixed(2) + (key === 'sharpe' ? '' : '%'),
    width: Math.abs(f[key]) / span * 100, left: (Math.min(0, f[key]) - min) / span * 100
  })) }
}))
</script>

<template>
  <div class="comparison">
    <section class="ui-card selection">
      <header>
        <strong>同类基金对比 · {{ funds.length }}/5</strong>
        <button v-if="funds.length" class="ui-btn" :disabled="checking" @click="remove()">清空并换类</button>
      </header>
      <div class="types" aria-label="排行类型">
        <button v-for="(label, key) in categories" :key="key" :aria-pressed="key === category"
          :disabled="checking || (!!funds.length && key !== category)" @click="category = key; notice = ''">{{ label }}</button>
      </div>
      <div v-if="funds.length < 5" class="picker" :inert="checking">
        <FundSearch compact @fund-selected="fund => add(fund.CODE, fund.NAME)" />
        <select class="ui-btn" aria-label="从排行添加" :disabled="pending || !rows.length" @change="pick">
          <option value="">{{ pending ? '加载排行中…' : rows.length ? categories[category] + ' · ' + rankingPeriod + '排行' : '暂无排行' }}</option>
          <option v-for="row in rows" :key="row.code" :value="row.code" :data-name="row.name" :disabled="codes.includes(row.code)">
            {{ row.code }} · {{ row.name }}
          </option>
        </select>
        <button v-if="failed" class="ui-btn" @click="$emit('retry')">重试排行</button>
        <select class="ui-btn" aria-label="从自选添加" @change="pick">
          <option value="">从自选添加</option>
          <option v-for="row in watchlist.watchlist" :key="row.fund_code" :value="row.fund_code" :data-name="row.fund_name" :disabled="codes.includes(row.fund_code)">
            {{ row.fund_code }} · {{ row.fund_name }}
          </option>
        </select>
      </div>
      <div v-if="funds.length" class="chips">
        <button v-for="(f, i) in funds" :key="f.code" :disabled="checking" :aria-label="'移除' + f.name" @click="remove(f.code)">
          <i :style="{ background: colors[i] }"></i>{{ f.name }} <small>{{ f.code }}</small> ×
        </button>
      </div>
      <small role="status" :class="{ warning: notice }">{{ checking ? '正在核验基金类型…' : notice ||
        (funds.length ? '已限定为' + funds[0].group + (funds.length === 1 ? '，再添加一只即可对比' : '') : '选择排行类型，或直接搜索、从自选添加。首只基金确定对比类型。') }}</small>
    </section>
    <template v-if="funds.length >= 2">
      <nav aria-label="对比维度">
        <button v-for="[key, label] in sections" :key="key" :aria-pressed="section === key"
          @click="section = key">{{ label }}</button>
      </nav>
      <KeepAlive :key="codes.join()">
        <PeerDisclosures v-if="section !== 'returns'" :funds="funds" :colors="colors" :section="section" />
      </KeepAlive>
      <template v-if="section === 'returns'">
      <section class="ui-card">
        <header>
          <SegmentedControl v-model="mode" :items="views" aria-label="对比指标" size="sm" />
          <SegmentedControl v-model="period" :items="ranges" aria-label="对比区间" size="xs" />
        </header>
        <p v-if="loading">正在对齐净值日期…</p>
        <p v-else-if="error">{{ error }} <button class="ui-btn" @click="retry++">重试</button></p>
        <template v-else-if="report">
          <small>{{ report.dates[0] }} 至 {{ report.dates.at(-1) }} · {{ report.dates.length }} 个共同净值日 · 按单位净值计算，未计分红再投资</small>
          <div ref="chart" class="plot"></div>
        </template>
      </section>
      <div v-if="report" class="panels">
        <section v-for="panel in panels" :key="panel.key" class="ui-card">
          <strong>{{ panel.title }}</strong>
          <small>{{ panel.hint }}</small>
          <div v-for="item in panel.items" :key="item.code" class="metric">
            <div><i :style="{ background: item.color }"></i><span :title="item.name">{{ item.name }}</span>
              <b :class="{ 'ui-text-up': panel.signed && item.value > 0, 'ui-text-down': panel.signed && item.value < 0 }">{{ item.label }}</b>
            </div>
            <div class="track">
              <div :style="{ background: item.color, left: item.left + '%', width: item.width + '%' }"></div>
              <em :style="{ left: panel.zero + '%' }"></em>
            </div>
          </div>
        </section>
      </div>
      <small v-if="report">按 252 个交易日年化，夏普比率采用算术平均收益和 2% 无风险年利率。共同涨跌样本不足 10 个时不计算风险指标，零波动时不计算夏普比率。</small>
      </template>
    </template>
  </div>
</template>

<style scoped>
.comparison { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); font-size: 14px; font-variant-numeric: tabular-nums; }
section { padding: 18px 20px; min-width: 0; }
.selection { overflow: visible; }
header, .picker, .types, .chips, .chips button, .metric > div { display: flex; align-items: center; gap: 10px; }
header, .picker, .types, .chips { flex-wrap: wrap; }
header { justify-content: space-between; }
.types, .chips, .picker { margin-top: 14px; }
.types button, .chips button { font: inherit; cursor: pointer; border-radius: 7px; border: 1px solid var(--border-default); padding: 7px 13px; color: var(--text-secondary); background: var(--bg-surface); }
.types button[aria-pressed=true] { color: var(--accent); background: var(--accent-soft); border-color: currentColor; font-weight: 600; }
.types button:disabled, .chips button:disabled { opacity: .56; cursor: default; }
.chips button { color: var(--text-primary); background: var(--bg-subtle); font-size: 13px; }
.chips button:hover, .types button:enabled:hover { border-color: var(--accent); }
.picker .fund-search { flex: 1 1 310px; min-width: 0; }
select { width: 180px; }
small { display: block; margin-top: 9px; color: var(--text-secondary); font-size: 12px; }
.chips small { margin: 0; }
.warning { color: var(--up); }
i { flex: none; height: 9px; width: 9px; border-radius: 50%; }
.plot { height: 280px; margin-top: 6px; }
nav { display: flex; border-bottom: 1px solid var(--border-default); gap: 22px; }
nav button { padding: 10px 2px; font-weight: 600; border: 0; background: transparent; color: var(--text-secondary); cursor: pointer; font-size: 14px; }
nav button[aria-pressed=true] { color: var(--accent); box-shadow: inset 0 -2px currentColor; }
.panels { display: grid; gap: 14px; grid-template-columns: repeat(3, minmax(0, 1fr)); }
.metric { margin-top: 18px; font-size: 13px; }
.metric span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.metric b { margin-left: auto; }
.track { height: 7px; background: var(--bg-muted); border-radius: 4px; margin-top: 8px; position: relative; }
.track div { position: absolute; height: 100%; border-radius: inherit; }
.track em { position: absolute; height: 13px; border-left: 1px solid var(--text-tertiary); }
@media(max-width: 980px) { .panels { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media(max-width: 680px) {
  .panels { grid-template-columns: 1fr; }
  nav { gap: 2px; justify-content: space-between; }
  nav button { font-size: 12px; padding: 10px 0; }
  section { padding: 14px; }
  .types { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
  .types button { padding: 6px 9px; }
  .picker .fund-search { flex-basis: 100%; }
  select { flex: 1; min-width: 0; }
}
</style>
