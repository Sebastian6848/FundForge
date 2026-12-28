<script setup>
import { computed, ref, shallowRef, watch } from 'vue'
import UiCard from '../../../../shared/components/UiCard.vue'
import { fundAPI } from '../../api'

const props = defineProps({
  info: { type: Object, required: true },
  expandable: Boolean,
  isExpanded: Boolean
})
defineEmits(['fund-select', 'expand'])
const period = defineModel('period', { type: String, default: '1m' })
const periods = { '1m': '近一月', '3m': '近三月', '6m': '近半年', '1y': '近一年', '2y': '近两年', '3y': '近三年', ytd: '今年来' }
const categories = [
  [/QDII|海外型/i, 'qdii', 'QDII'],
  [/FOF|基金中基金/i, 'fof', 'FOF'],
  [/指数|ETF/i, 'zs', '指数型'],
  [/混合/, 'hh', '混合型'],
  [/债券|纯债/, 'zq', '债券型'],
  [/股票/, 'gp', '股票型']
]
const group = computed(() => {
  const { fund_type, fund_name, is_hb } = props.info
  if ([true, 1, '1', 'true'].includes(is_hb) || /货币/.test(fund_type)) return null
  const label = fund_type || ''
  return categories.find(([pattern]) => pattern.test(label || fund_name))
})
const board = shallowRef(null)
const loading = ref(false)
const retry = ref(0)
watch([group, period, retry], async ([category, range], _, cleanup) => {
  board.value = null
  loading.value = Boolean(category)
  if (!category) return
  const controller = new AbortController()
  cleanup(() => controller.abort())
  const { signal } = controller
  try {
    const { data } = await fundAPI.getRankings({ category: category[1], period: range, page_size: 20 }, signal)
    if (!signal.aborted && data.success) board.value = data
  } catch {
    if (!signal.aborted) board.value = null
  } finally {
    if (!signal.aborted) loading.value = false
  }
}, { immediate: true })

const metrics = computed(() => {
  const columns = { daily_return: '日涨幅', return1w: '近一周', ...Object.fromEntries(
    Object.entries(periods).map(([key, label]) => [key === 'ytd' ? key : 'return' + key, label])
  ) }
  const sort = period.value === 'ytd' ? 'ytd' : 'return' + period.value
  return [sort, ...Object.keys(columns).filter(key => key !== sort)].map(key => [key, columns[key]])
})
const percent = value => value == null ? '—' : (value > 0 ? '+' : '') + value.toFixed(2) + '%'
</script>

<template>
  <UiCard title="同类型基金涨幅榜" :meta="group?.[2]" :expandable="expandable"
    :expanded="isExpanded" @expand="$emit('expand')">
    <template #actions>
      <select v-if="group" v-model="period" aria-label="同类涨幅排序周期" class="ui-btn">
        <option v-for="(label, key) in periods" :key="key" :value="key">{{ label }}</option>
      </select>
    </template>
    <div v-if="!group" class="status">该基金类型暂无可比的收益排行</div>
    <div v-else-if="loading" class="status">正在加载同类排行…</div>
    <div v-else-if="!board?.data?.length" class="status">
      暂无排行数据 <button class="ui-btn" @click="retry++">重试</button>
    </div>
    <template v-else>
      <p>{{ board.source === 'ths' ? '同花顺' : '天天基金' }} · {{ group[2] }} · 共 {{ board.total_count }} 条 · 按{{ periods[period] }}收益率展示前 {{ board.data.length }} 名 · A/C 等份额分列</p>
      <div class="peer-table" :class="{ expanded: isExpanded }">
        <table class="ui-data-table">
          <thead><tr>
            <th>排名 / 基金名称</th>
            <th>{{ metrics[0][1] }} ↓</th>
            <th>单位净值</th><th>净值日</th>
            <th v-for="[key, label] in metrics.slice(1)" :key="key">{{ label }}</th>
          </tr></thead>
          <tbody>
            <tr v-for="row in board.data" :key="row.code" :class="{ current: row.code === info.fund_code }"
              @click="$emit('fund-select', row.code)">
              <td><button type="button" :title="row.name">
                <b>{{ row.rank }}</b><span>{{ row.name }}<small>{{ row.code }} {{ row.code === info.fund_code ? '· 当前基金' : '' }}</small></span>
              </button></td>
              <template v-for="([key], index) in metrics" :key="key">
                <td :class="{ gain: row[key] > 0, loss: row[key] < 0 }"><span>{{ percent(row[key]) }}</span></td>
                <template v-if="!index">
                  <td><span>{{ row.nav?.toFixed(4) ?? '—' }}</span></td><td><span>{{ row.navDate || '—' }}</span></td>
                </template>
              </template>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </UiCard>
</template>

<style scoped>
.status, p { color: var(--text-secondary); font-size: 12px; margin: 0 0 12px; }
.peer-table { overflow: auto; max-height: 465px; }
.expanded { max-height: none; }
th, td { text-align: right; white-space: nowrap; }
th:first-child, td:first-child { position: sticky; left: 0; text-align: left; }
th:first-child { z-index: 2; }
td:first-child { background: var(--bg-surface); }
tbody tr { cursor: pointer; }
tbody tr:is(:hover, :focus-within, .current) td:not(:nth-child(2)) { background-color: var(--bg-subtle); }
:is(td, th):nth-child(2) {
  font-weight: 700;
  background-color: var(--bg-surface);
  background-image: linear-gradient(var(--accent-soft), var(--accent-soft));
}
td > * { display: inline-block; transform-origin: right center; transition: transform 140ms ease; }
td > button { transform-origin: left center; }
tbody tr:is(:hover, :focus-within, .current) td > * { transform: scale(1.055); }
@media (prefers-reduced-motion: reduce) {
  td > * { transition: none; }
}
td.gain { color: var(--up); }
td.loss { color: var(--down); }
td button { background: transparent; border: 0; padding: 0; font: inherit; display: flex; align-items: center; text-align: left; color: inherit; font-weight: 600; cursor: pointer; }
b { width: 28px; color: var(--text-tertiary); }
tr:nth-child(-n+3) b { color: var(--accent); }
button span { max-width: clamp(120px, 18vw, 270px); overflow: hidden; text-overflow: ellipsis; }
small { display: block; color: var(--text-tertiary); font-weight: 400; margin-top: 2px; }
</style>
