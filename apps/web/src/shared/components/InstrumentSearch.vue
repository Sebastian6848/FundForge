<template>
  <div class="stock-search" @focusout="blur">
    <div class="search-box">
      <span class="search-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
          <circle cx="11" cy="11" r="7" />
          <path d="M21 21l-4.3-4.3" />
        </svg>
      </span>
      <input
        ref="input" class="search-input"
        v-model="query"
        role="combobox"
        :aria-label="picker ? pickerName : includeFunds ? '搜索基金和股票' : '搜索股票'"
        :aria-controls="id"
        :aria-expanded="expanded"
        :aria-activedescendant="open && items.length ? id + '-' + active : undefined"
        maxlength="64"
        :placeholder="picker ? '输入' + pickerName + '或代码' : includeFunds ? '搜索基金、股票名称或代码' : '搜索股票名称、拼音或代码'"
        autocomplete="off"
        @focus="open = true"
        @keydown.down.prevent="move(1)"
        @keydown.up.prevent="move(-1)"
        @keydown.esc="input.blur()"
        @keydown.enter.prevent="!$event.isComposing && submit()"
      />
      <button v-if="!picker" type="button" class="search-btn" @mousedown.prevent @click="search">搜索</button>
    </div>
    <div v-if="expanded" :id="id" class="search-results" role="listbox">
      <p v-if="!term">{{ includeFunds ? '输入名称、拼音或代码搜索基金和股票' : '跨市场速查' }}</p>
      <p v-else-if="pending">正在搜索…</p>
      <p v-else-if="failed.length">{{ failed.join('、') }}搜索暂时不可用，请重试</p>
      <p v-else-if="!items.length">未找到结果，请尝试代码或英文名称</p>
      <p v-if="ambiguous">请选择基金或股票，使用方向键切换后按回车</p>
      <button
        v-for="(row, i) in items"
        :id="id + '-' + i"
        :key="row.CODE || row.symbol"
        type="button"
        role="option" class="search-item"
        :aria-selected="active === i"
        @mousedown.prevent
        @click="select(row)"
        @mouseenter="active = i"
      >
        <span class="search-code">{{ row.CODE || displayCode(row.symbol) }}</span>
        <span class="search-name">{{ row.NAME || row.name }}</span>
        <small class="search-type">{{ row.CODE ? '基金' : includeFunds ? '股票' : row.board || row.exchange || row.market }}</small>
      </button>
    </div>
  </div>
</template>
<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { displayCode, searchStocks } from '../../features/stocks/api'
import { fundAPI } from '../../features/funds/api'

const props = defineProps({ includeFunds: Boolean, picker: String })
const id = props.picker ? 'ledger-options' : 'stock-options'
const pickerName = computed(() => props.picker === 'fund' ? '基金名称' : '股票名称')
const emit = defineEmits(['fund-selected', 'pick'])

const router = useRouter()
const input = ref()
const query = ref('')
const term = computed(() => query.value.trim())
const active = ref(0)
const open = ref(false)
const expanded = computed(() => open.value && (!props.picker || !!term.value))
const pending = ref(0)
const failed = ref([])
const funds = ref([])
let submitted = false
const chosen = ref(false)
const ambiguous = ref(false)
const matches = ref([])
const examples = [
  ['贵州茅台', '600519.SH', '上交所'],
  ['平安银行', '000001.SZ', '深市主板'],
  ['宁德时代', '300750.SZ', '创业板'],
  ['中芯国际', '688981.SH', '科创板'],
  ['纬达光电', '920001.BJ', '北交所'],
  ['腾讯控股', '0700.HK', '港交所'],
  ['苹果', 'AAPL', 'Nasdaq'],
  ['丰田汽车', '7203.T', '东京'],
  ['SAP', 'SAP.DE', '德国']
].map(([name, symbol, exchange]) => ({ name, symbol, exchange }))
const stocks = computed(() => {
  if (!term.value) return props.includeFunds ? [] : examples
  const code = term.value.toUpperCase()
  if (props.includeFunds && (pending.value || funds.value.length)) return matches.value
  const direct = { name: '按代码查询', symbol: code }
  const explicit = /^(?:(?:SH|SZ|BJ)?[0-9]{6}|(?:HK)?[0-9]{4,5}|[A-Z0-9-]+[.][A-Z]{1,4})$/.test(code)
  if (
    explicit &&
    !matches.value.some(
      (row) =>
        row.symbol.toUpperCase() === code ||
        displayCode(row.symbol) === code ||
        (row.market === 'CN' && row.symbol.slice(2) === code) ||
        (row.market === 'HK' && Number(row.symbol.split('.')[0]) === Number(code.replace(/^HK/, '')))
    )
  )
    return [direct, ...matches.value]
  if (!matches.value.length && /^[A-Z]{1,6}(-[A-Z])?$/.test(code)) return [direct]
  return matches.value
})
const items = computed(() => {
  if (props.picker === 'fund') return funds.value
  if (props.picker === 'stock') return matches.value.filter(row =>
    /^(?:(?:60|68|00|30)\d{4}|[48]\d{5}|920\d{3})\.(SH|SZ|BJ)$/.test(displayCode(row.symbol)))
  if (!props.includeFunds) return stocks.value
  if (stocks.value.some(row => displayCode(row.symbol) === term.value.toUpperCase())) {
    return [...stocks.value, ...funds.value]
  }
  // Keep both asset classes visible even for ambiguous six-digit codes.
  const list = []
  for (let i = 0; i < Math.max(funds.value.length, stocks.value.length); i++) {
    if (funds.value[i]) list.push(funds.value[i])
    if (stocks.value[i]) list.push(stocks.value[i])
  }
  return list
})
watch(term, (q, _, cleanup) => {
  submitted = false
  chosen.value = ambiguous.value = false
  matches.value = []
  funds.value = []
  active.value = 0
  failed.value = []
  pending.value = q ? (props.includeFunds ? 2 : 1) : 0
  if (!q) return
  const c = new AbortController()
  async function load(label, request, target) {
    try {
      const { data } = await request(q, c.signal)
      if (c.signal.aborted) return
      const selected = items.value[active.value]
      target.value = Array.isArray(data) ? data : data.data || []
      if ((chosen.value || active.value) && selected) active.value = Math.max(0, items.value.indexOf(selected))
    } catch {
      if (!c.signal.aborted) failed.value.push(label)
    } finally {
      if (!c.signal.aborted) {
        pending.value--
        if (!pending.value && submitted && open.value) submit()
      }
    }
  }
  const timer = setTimeout(() => {
    if (props.picker !== 'fund') load('股票', searchStocks, matches)
    if (props.includeFunds || props.picker === 'fund') load('基金', fundAPI.searchFunds, funds)
  }, 250)
  cleanup(() => {
    clearTimeout(timer)
    c.abort()
  })
})
function search() {
  input.value.focus()
  if (term.value) submit()
}
function submit() {
  if (pending.value && (props.picker || props.includeFunds || !/[0-9.]/.test(term.value))) submitted = true
  else if (props.includeFunds && /^\d{6}$/.test(term.value) &&
    funds.value.length && stocks.value.length && !chosen.value) {
    submitted = false
    ambiguous.value = true
  } else select(items.value[active.value])
}
function move(delta) {
  if (!items.value.length) return
  chosen.value = true
  submitted = false
  active.value = (active.value + delta + items.value.length) % items.value.length
  nextTick(() => document.getElementById(id + '-' + active.value)?.scrollIntoView({ block: 'nearest' }))
}
function blur(event) {
  if (!event.currentTarget.contains(event.relatedTarget)) {
    open.value = false
    submitted = false
  }
}
function select(row) {
  if (!row) return
  if (props.picker) emit('pick', { name: row.NAME || row.name, code: row.CODE || displayCode(row.symbol).slice(0, 6) })
  else if (row.CODE) emit('fund-selected', row)
  else router.push({ name: 'stock', params: { code: displayCode(row.symbol) } })
  query.value = ''
  open.value = false
  input.value.blur()
}
</script>
<style scoped src="./instrument-search.css"></style>
<style scoped>
.stock-search { position: relative; color: var(--text-secondary); }
p { font-size: 12px; padding: 8px; }
.search-item { width: 100%; background: none; border: none; text-align: left; }
</style>
