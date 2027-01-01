<script setup>
import { computed, ref, shallowRef, watch } from 'vue'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'
import { useRoute, useRouter } from 'vue-router'
import { useWorkspace } from '../../../app/workspace'
import FundComparison from '../../comparison/components/FundComparison.vue'
import { fundAPI } from '../../funds/api'
import { stockOverview } from '../../stocks/api'

const props = defineProps({ kind: { type: String, required: true } })
const stock = computed(() => props.kind === 'stock')
const workspace = useWorkspace()
const route = useRoute()
const router = useRouter()
const comparing = computed(() => !stock.value && route.query.tab === 'compare')
const modes = [{ value: 'cap', label: '大市值' }, { value: 'gain', label: '涨幅榜' }]
const categories = { gp: '股票型', hh: '混合型', zs: '指数型', zq: '债券型', qdii: 'QDII', fof: 'FOF' }
const periods = { '1m': '近一月', '3m': '近三月', '6m': '近半年', '1y': '近一年', '3y': '近三年' }
const exchanges = { all: '全部', sh: '上交所', sz: '深交所', bj: '北交所' }
const exchange = computed(() => Object.hasOwn(exchanges, route.query.exchange) ? route.query.exchange : 'all')
const mode = computed(() => route.query.mode === 'gain' ? 'gain' : 'cap')
const size = computed(() => [20, 50, 100].includes(Number(route.query.size)) ? Number(route.query.size) : 50)
const page = computed(() => /^[1-9]\d{0,5}$/.test(route.query.page) ? Number(route.query.page) : 1)
const rankings = ref()
function choose(params) {
  router.replace({ name: 'stockList', query: { ...route.query, page: undefined, ...params } })
}
function goTo(n) {
  choose({ page: n })
  rankings.value?.scrollIntoView({ block: 'start' })
}
const category = ref('gp')
watch(comparing, active => {
  if (active && workspace.compareFunds.length) category.value = workspace.compareFunds[0].category
}, { immediate: true })
const period = ref('1m')
const refresh = ref(0)
const board = shallowRef(null)
const breadthLabels = ['≤ −5%', '(−5%, −2%]', '跌不足 2%', '平盘', '涨不足 2%', '[2%, 5%)', '≥ 5%']
const breadth = computed(() => {
  const bins = board.value?.breadth
  if (!bins?.length) return null
  const down = bins[0] + bins[1] + bins[2]
  const up = bins[4] + bins[5] + bins[6]
  return { down, up, flat: bins[3], total: down + bins[3] + up, max: Math.max(1, ...bins) }
})
const pending = ref(false)
const failed = ref(false)

watch([stock, category, period, refresh, exchange, mode, size, page], async (_, __, cleanup) => {
  const controller = new AbortController()
  const { signal } = controller
  cleanup(() => controller.abort())
  pending.value = true
  failed.value = false
  board.value = null
  try {
    const { data } = stock.value
      ? await stockOverview({ exchange: exchange.value, mode: mode.value, page: page.value, page_size: size.value }, signal)
      : await fundAPI.getRankings({ category: category.value, period: period.value, page: 1, page_size: 20 }, signal)
    if (signal.aborted) return
    if (!data.success) failed.value = true
    else board.value = data
  } catch {
    if (!signal.aborted) failed.value = true
  } finally {
    if (!signal.aborted) pending.value = false
  }
}, { immediate: true })

const large = computed(() => mode.value === 'cap')
const rows = computed(() => board.value?.data || [])
const pages = computed(() => Math.ceil((board.value?.total || 0) / size.value))
const offset = computed(() => stock.value ? ((board.value?.page || 1) - 1) * size.value : 0)
function count(key) {
  const counts = board.value?.counts
  if (!counts || board.value.missing.includes(key)) return '—'
  return (key === 'all' ? Object.values(counts).reduce((sum, n) => sum + n, 0) : counts[key]).toLocaleString('zh-CN')
}

const stockColumns = [
  ['sector', '行业'], ['industry', '细分板块'], ['sectorPct', '行业涨跌', 'percent'],
  ['cap', '总市值（亿元）'], ['price', '最新价（元）'], ['pct', '涨跌幅', 'percent']
]
const fundColumns = [
  ['navDate', '净值日'], ['nav', '单位净值'], ['daily_return', '日涨幅', 'percent'],
  ...Object.entries(periods).map(([key, label]) => ['return' + key, label, 'percent'])
]
const pricesOnly = computed(() => stock.value && exchange.value === 'bj' && !rows.value.some(row => row.sector))
const columns = computed(() => {
  if (!stock.value) return fundColumns
  return pricesOnly.value ? stockColumns.slice(3) : stockColumns
})
const sortKey = computed(() => stock.value ? (large.value ? 'cap' : 'pct') : 'return' + period.value)
function format(row, [key, , type]) {
  const value = row[key]
  if (value == null || value === '') return '—'
  if (type === 'percent') return percent(value)
  if (key === 'cap') return (value / 1e8).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  if (key === 'price') return Number(value).toFixed(2)
  if (key === 'nav') return Number(value).toFixed(4)
  return value
}
const captured = computed(() => board.value?.captured_at && new Date(board.value.captured_at).toLocaleString('zh-CN'))
function percent(value) {
  return value == null ? '—' : (value > 0 ? '+' : '') + Number(value).toFixed(2) + '%'
}
</script>

<template>
  <nav v-if="!stock" class="fund-tabs" aria-label="基金研究分区">
    <button :aria-pressed="!comparing" @click="router.replace('/fund')">收益排行</button>
    <button :aria-pressed="comparing" @click="router.replace('/fund?tab=compare')">
      基金对比{{ workspace.compareFunds.length ? ' · ' + workspace.compareFunds.length : '' }}
    </button>
  </nav>
  <FundComparison v-if="comparing" v-model:category="category" :categories="categories"
    :rows="rows" :pending="pending" :failed="failed" :ranking-period="periods[period]" @retry="refresh++" />
  <section v-else ref="rankings" class="ui-card rankings">
    <header>
      <div>
        <h2>{{ stock ? 'A 股速览' : '基金收益排行' }}</h2>
        <small v-if="stock">
          {{ large ? '按总市值从高到低排序' : '仅列出上涨股票，按涨幅排序' }}
          <template v-if="captured"> · {{ board.stale ? '历史快照' : '采集于' }} {{ captured }}</template>
        </small>
        <small v-else>按{{ periods[period] }}收益率排序 · 不同份额分别列示</small>
      </div>
      <div class="controls">
        <SegmentedControl v-if="stock" :model-value="mode" @update:model-value="choose({ mode: $event })" :items="modes" aria-label="股票排序" />
        <template v-else>
          <select v-model="category" class="ui-btn" aria-label="基金类型">
            <option v-for="(label, key) in categories" :key="key" :value="key">{{ label }}</option>
          </select>
          <select v-model="period" class="ui-btn" aria-label="收益周期">
            <option v-for="(label, key) in periods" :key="key" :value="key">{{ label }}</option>
          </select>
        </template>
        <button class="ui-btn" :disabled="pending" @click="refresh++">{{ failed ? '重试' : '刷新' }}</button>
      </div>
    </header>
    <template v-if="stock">
      <div class="venues" role="group" aria-label="交易所">
        <button v-for="(label, key) in exchanges" :key="key" :aria-pressed="exchange === key"
          @click="choose({ exchange: key })">{{ label }} <span>{{ count(key) }}</span></button>
        <select class="ui-btn" :value="size" aria-label="每页数量" @change="choose({ size: $event.target.value })">
          <option v-for="n in [20, 50, 100]" :key="n" :value="n">每页 {{ n }} 只</option>
        </select>
      </div>
      <figure v-if="breadth" class="breadth">
        <figcaption>
          <strong>涨跌分布</strong>
          <span>已获取 {{ breadth.total }} 只股票行情</span>
          <div class="breadth-counts">
            <span class="ui-text-down">下跌 <b>{{ breadth.down }}</b></span>
            <span>平盘 <b>{{ breadth.flat }}</b></span>
            <span class="ui-text-up">上涨 <b>{{ breadth.up }}</b></span>
          </div>
        </figcaption>
        <div class="histogram">
          <div v-for="(n, i) in board.breadth" :key="i" :class="i < 3 ? 'ui-text-down' : i > 3 ? 'ui-text-up' : ''">
            <b>{{ n }}</b>
            <i :style="{ '--ratio': n / breadth.max }"></i>
            <span>{{ breadthLabels[i] }}</span>
          </div>
        </div>
      </figure>
      <small v-if="board?.excluded && exchange !== 'bj'" class="note">沪深有 {{ board.excluded }} 只股票缺少有效行情，暂未计入榜单。</small>
      <small v-if="board?.missing.length" class="note">{{ board.missing.map(key => exchanges[key]).join('、') }}行情暂不可用，榜单仅统计已获取的股票。</small>
    </template>
    <p v-if="pending || failed || !rows.length" role="status">
      {{ pending ? '正在加载列表…' : failed ? '列表加载失败，请重试或使用顶部搜索。' : stock && !large && !board?.missing.includes(exchange) ? '当前范围暂无上涨股票。' : '暂无符合条件的数据，可使用顶部搜索。' }}
    </p>
    <div v-else class="table-scroll" :class="[kind, { 'prices-only': pricesOnly }]">
      <div class="line heading">
        <span>序号</span><span>{{ stock ? '股票' : '基金' }}</span>
        <span v-for="[key, label] in columns" :key="key" :class="{ sorted: key === sortKey }">
          {{ label }}{{ key === sortKey ? ' ↓' : '' }}
        </span>
      </div>
      <RouterLink v-for="(row, index) in rows" :key="row.code" class="line entry"
        :to="{ name: kind, params: { code: row.code } }">
        <span>{{ offset + index + 1 }}</span>
        <span><strong>{{ row.name || row.code }}</strong><small>{{ row.code }} {{ stock ? exchanges[row.exchange] : '' }}</small></span>
        <span v-for="col in columns" :key="col[0]" :class="{
          sorted: col[0] === sortKey,
          'ui-text-up': col[2] === 'percent' && row[col[0]] > 0,
          'ui-text-down': col[2] === 'percent' && row[col[0]] < 0
        }">{{ format(row, col) }}</span>
      </RouterLink>
    </div>
    <footer v-if="stock && rows.length">
      <span>第 {{ offset + 1 }}–{{ offset + rows.length }} 只，共 {{ board.total }} 只</span>
      <div class="controls">
        <button class="ui-btn" :disabled="board.page <= 1" @click="goTo(board.page - 1)">上一页</button>
        <select class="ui-btn" :value="board.page" aria-label="跳转页码" @change="goTo(Number($event.target.value))">
          <option v-for="n in pages" :key="n" :value="n">{{ n }} / {{ pages }}</option>
        </select>
        <button class="ui-btn" :disabled="board.page >= pages" @click="goTo(board.page + 1)">下一页</button>
      </div>
    </footer>
  </section>
</template>

<style scoped>
.breadth {
  margin: 0 22px 16px;
  padding: 12px 16px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-radius: 10px;
  color: var(--text-secondary);
  font-size: 12px;
  container-type: inline-size;
}
.breadth figcaption, .breadth-counts { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.breadth strong { color: var(--text-primary); font-size: 14px; }
.breadth-counts { margin-left: auto; gap: 18px; }
.breadth b { font: 600 14px var(--font-num); }
.histogram { display: grid; grid-template-columns: repeat(7, 1fr); margin-top: 10px; }
.histogram div { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 3px; }
.histogram i { width: min(48%, 54px); height: calc(32px * var(--ratio)); background: currentColor; opacity: .8; border-radius: 4px 4px 0 0; }
.histogram span {
  width: 100%;
  margin-top: -3px;
  padding-top: 6px;
  border-top: 1px solid var(--border-strong);
  color: var(--text-secondary);
  text-align: center;
}
@container (max-width: 560px) {
  .breadth figcaption { gap: 6px; justify-content: space-between; }
  .breadth-counts { width: 100%; justify-content: space-between; gap: 4px; }
  .histogram { grid-template-columns: 1fr; gap: 4px; border-top: 1px solid var(--border-default); padding-top: 8px; }
  .histogram div { display: grid; grid-template-columns: 80px 1fr 44px; gap: 6px; }
  .histogram span { order: -1; margin: 0; padding: 0; border: 0; text-align: left; }
  .histogram i { width: calc(100% * var(--ratio)); height: 7px; border-radius: 0 4px 4px 0; }
  .histogram b { order: 1; text-align: right; font-size: 13px; }
}

.fund-tabs { display: flex; gap: 24px; margin-bottom: 16px; border-bottom: 1px solid var(--border-default); }
.fund-tabs button { background: transparent; border: none; cursor: pointer; padding: 4px 2px 12px; color: var(--text-secondary); font-size: 15px; font-weight: 600; border-bottom: 2px solid transparent; }
.fund-tabs button[aria-pressed=true] { color: var(--accent); border-color: currentColor; }
.venues, footer { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 0 22px 14px; }
.venues button { background: var(--bg-subtle); color: var(--text-secondary); border: 1px solid transparent; border-radius: 6px; padding: 7px 12px; cursor: pointer; font: inherit; font-size: 13px; }
.venues button:hover, .venues button[aria-pressed=true] { color: var(--accent); border-color: currentColor; background: var(--bg-surface); }
.venues span { margin-left: 4px; font-size: 12px; font-weight: 600; }
.venues select { margin-left: auto; }
.note { margin: 0 22px 14px; }
footer { justify-content: space-between; border-top: 1px solid var(--border-subtle); padding-top: 14px; color: var(--text-secondary); font-size: 13px; }
.rankings { scroll-margin-top: 80px; font-size: 14px; font-variant-numeric: tabular-nums; }
header, .controls { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
header { justify-content: space-between; padding: 18px 22px; }
h2 { font-size: 18px; margin: 0; }
small { display: block; color: var(--text-secondary); font-size: 12px; margin-top: 3px; }
p { padding: 50px 16px; text-align: center; color: var(--text-secondary); }
.line {
  display: grid;
  grid-template-columns: var(--columns);
  min-width: var(--table-width);
  align-items: center;
  gap: 10px;
  padding: 8px 18px;
  font-size: 13px;
  color: var(--text-primary);
  border-top: 1px solid var(--border-subtle);
  text-decoration: none;
}
.heading { background: var(--bg-subtle); font-size: 12px; color: var(--text-secondary); }
.line > :first-child { color: var(--text-secondary); }
.table-scroll { overflow-x: auto; }
.stock {
  --columns: 36px 1.4fr 1.35fr 1.55fr 1fr 1.2fr 1fr 1fr;
  --table-width: 880px;
}
.fund {
  --columns: 36px minmax(178px, 2.5fr) 96px 76px repeat(6, minmax(74px, 1fr));
  --table-width: 960px;
}
.line > :nth-child(n+3) { text-align: right; }
.stock:not(.prices-only) .line > :is(:nth-child(3), :nth-child(4)) { text-align: left; }
.stock.prices-only { --columns: 36px 2fr 1.5fr 1fr 1fr; --table-width: 580px; }
.sorted { font-weight: 700; }
.heading .sorted { color: var(--accent); }
.entry { background: var(--bg-surface); }
.entry:hover, .entry:focus-visible { background: var(--bg-hover); }
.entry:hover strong, .entry:focus-visible strong { color: var(--accent); }
.line > :nth-child(2) {
  position: sticky;
  left: 0;
  background: inherit;
  padding: 8px;
  margin: -8px 0;
  align-self: stretch;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
@media (max-width: 680px) {
  header { padding: 14px; }
  .breadth { margin-inline: 12px; padding: 10px 12px; }
  .venues { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; padding-inline: 12px; }
  .venues button { padding-inline: 2px; }
  .venues span { display: block; margin: 3px 0 0; }
  .venues select { grid-column: 1 / -1; }
  footer { justify-content: center; padding-inline: 8px; }
  footer .controls { gap: 5px; }
  .line { padding-inline: 8px; gap: 6px; }
  .line > :nth-child(-n+2) { order: -3; }
  .line > .sorted { order: -2; }
  .stock .line > :is(:nth-child(6), :nth-child(8)):not(.sorted) { order: -1; }
  .stock.prices-only { --columns: 34px 104px 100px 100px 100px; --table-width: 480px; }
  .stock { --columns: 34px 104px 100px 100px 110px 136px 80px 90px; --table-width: 796px; }
  .fund { --columns: 26px 136px 78px 88px 72px repeat(5, 76px); --table-width: 850px; }
}
</style>
