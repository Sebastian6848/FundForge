<script setup>
import { computed, ref, shallowRef, watch } from 'vue'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'
import { fundAPI } from '../../funds/api'
import { marketAPI } from '../../market/api'

const props = defineProps({ kind: { type: String, required: true } })
const stock = computed(() => props.kind === 'stock')
const modes = [{ value: 'cap', label: '大市值' }, { value: 'gain', label: '涨幅榜' }]
const categories = { gp: '股票型', hh: '混合型', zs: '指数型', zq: '债券型', qdii: 'QDII', fof: 'FOF' }
const periods = { '1m': '近一月', '3m': '近三月', '6m': '近半年', '1y': '近一年', '3y': '近三年' }
const mode = ref('cap')
const category = ref('gp')
const period = ref('1m')
const refresh = ref(0)
const board = shallowRef(null)
const pending = ref(false)
const failed = ref(false)

watch([stock, category, period, refresh], async (_, __, cleanup) => {
  const controller = new AbortController()
  const { signal } = controller
  cleanup(() => controller.abort())
  pending.value = true
  failed.value = false
  board.value = null
  try {
    const { data } = stock.value
      ? await marketAPI.heatmap('cn', signal)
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
const rows = computed(() => {
  const data = board.value?.data || []
  if (!stock.value) return data
  const members = data.flatMap(sector => {
    const stocks = large.value ? sector.leaders : sector.industries.flatMap(group =>
      group.stocks.filter(row => row.pct > 0).map(row => ({ ...row, industry: group.name }))
    )
    return stocks.map(row => ({ ...row, sector: sector.name, sectorPct: sector.pct }))
  })
  const field = large.value ? 'cap' : 'pct'
  return members.sort((a, b) => b[field] - a[field]).slice(0, 20)
})

const stockColumns = [
  ['sector', '行业'], ['industry', '细分板块'], ['sectorPct', '行业涨跌', 'percent'],
  ['cap', '市值（亿元）'], ['price', '最新价（元）'], ['pct', '涨跌幅', 'percent']
]
const fundColumns = [
  ['navDate', '净值日'], ['nav', '单位净值'], ['daily_return', '日涨幅', 'percent'],
  ...Object.entries(periods).map(([key, label]) => ['return' + key, label, 'percent'])
]
const columns = computed(() => stock.value ? stockColumns : fundColumns)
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
  <section class="ui-card rankings">
    <header>
      <div>
        <h2>{{ stock ? 'A 股速览' : '基金收益排行' }}</h2>
        <small v-if="stock">
          {{ large ? '各行业市值前五名中按市值排序' : '按最近交易日涨幅排序' }}
          <template v-if="captured"> · {{ board.stale ? '历史快照' : '采集于' }} {{ captured }}</template>
        </small>
        <small v-else>按{{ periods[period] }}收益率排序 · 不同份额分别列示</small>
      </div>
      <div class="controls">
        <SegmentedControl v-if="stock" v-model="mode" :items="modes" aria-label="股票排序" />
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
    <p v-if="pending || failed || !rows.length" role="status">
      {{ pending ? '正在加载列表…' : failed ? '列表加载失败，请重试或使用顶部搜索。' : '暂无符合条件的数据，可使用顶部搜索。' }}
    </p>
    <div v-else class="table-scroll" :class="kind">
      <div class="line heading">
        <span>序号</span><span>{{ stock ? '股票' : '基金' }}</span>
        <span v-for="[key, label] in columns" :key="key" :class="{ sorted: key === sortKey }">
          {{ label }}{{ key === sortKey ? ' ↓' : '' }}
        </span>
      </div>
      <RouterLink v-for="(row, index) in rows" :key="row.code" class="line entry"
        :to="{ name: kind, params: { code: row.code } }">
        <span>{{ index + 1 }}</span>
        <span><strong>{{ row.name || row.code }}</strong><small>{{ row.code }}</small></span>
        <span v-for="col in columns" :key="col[0]" :class="{
          sorted: col[0] === sortKey,
          'ui-text-up': col[2] === 'percent' && row[col[0]] > 0,
          'ui-text-down': col[2] === 'percent' && row[col[0]] < 0
        }">{{ format(row, col) }}</span>
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.rankings { font-size: 14px; font-variant-numeric: tabular-nums; }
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
.stock .line > :is(:nth-child(3), :nth-child(4)) { text-align: left; }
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
  .line { padding-inline: 8px; gap: 6px; }
  .line > :nth-child(-n+2) { order: -3; }
  .line > .sorted { order: -2; }
  .stock .line > :is(:nth-child(6), :nth-child(8)):not(.sorted) { order: -1; }
  .stock { --columns: 26px 96px 100px 100px 110px 136px 80px 90px; --table-width: 796px; }
  .fund { --columns: 26px 136px 78px 88px 72px repeat(5, 76px); --table-width: 850px; }
}
</style>
