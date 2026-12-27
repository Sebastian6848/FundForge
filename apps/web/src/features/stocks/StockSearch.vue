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
        aria-label="搜索股票"
        aria-controls="stock-options"
        :aria-expanded="open"
        :aria-activedescendant="open && items.length ? 'stock-' + active : undefined"
        maxlength="64"
        placeholder="搜索股票名称、拼音或代码"
        autocomplete="off"
        @focus="open = true"
        @keydown.down.prevent="move(1)"
        @keydown.up.prevent="move(-1)"
        @keydown.esc="input.blur()"
        @keydown.enter="!$event.isComposing && submit()"
      />
      <button type="button" class="search-btn" @mousedown.prevent @click="search">搜索</button>
    </div>
    <div v-if="open" id="stock-options" class="search-results" role="listbox">
      <p v-if="!term">跨市场速查</p>
      <p v-else-if="pending">正在搜索…</p>
      <p v-else-if="failed">搜索暂时不可用，可直接输入代码</p>
      <p v-else-if="!items.length">未找到股票，请尝试代码或英文名称</p>
      <button
        v-for="(row, i) in items"
        :id="'stock-' + i"
        :key="row.symbol"
        type="button"
        role="option" class="search-item"
        :aria-selected="active === i"
        @mousedown.prevent
        @click="select(row)"
        @mouseenter="active = i"
      >
        <span class="search-code">{{ displayCode(row.symbol) }}</span>
        <span class="search-name">{{ row.name }}</span>
        <small class="search-type">{{ row.board || row.exchange || row.market }}</small>
      </button>
    </div>
  </div>
</template>
<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { displayCode, searchStocks } from './api'

const router = useRouter()
const input = ref()
const query = ref('')
const term = computed(() => query.value.trim())
const active = ref(0)
const open = ref(false)
const pending = ref(false)
const failed = ref(false)
let submitted = false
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
const items = computed(() => {
  if (!term.value) return examples
  const code = term.value.toUpperCase()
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
watch(term, (q, _, cleanup) => {
  submitted = false
  matches.value = []
  active.value = 0
  failed.value = false
  pending.value = !!q
  if (!q) return
  const c = new AbortController()
  const timer = setTimeout(async () => {
    try {
      const { data } = await searchStocks(q, c.signal)
      if (!c.signal.aborted) matches.value = data
    } catch {
      if (!c.signal.aborted) failed.value = true
    } finally {
      if (!c.signal.aborted) {
        pending.value = false
        if (submitted && open.value) select(items.value[0])
      }
    }
  }, 300)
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
  if (pending.value && !/[0-9.]/.test(term.value)) submitted = true
  else select(items.value[active.value])
}
function move(delta) {
  if (!items.value.length) return
  active.value = (active.value + delta + items.value.length) % items.value.length
  nextTick(() => document.getElementById('stock-' + active.value)?.scrollIntoView({ block: 'nearest' }))
}
function blur(event) {
  if (!event.currentTarget.contains(event.relatedTarget)) {
    open.value = false
    submitted = false
  }
}
function select(row) {
  if (!row) return
  router.push({ name: 'stock', params: { code: displayCode(row.symbol) } })
  query.value = ''
  open.value = false
  input.value.blur()
}
</script>
<style scoped src="../../shared/components/instrument-search.css"></style>
<style scoped>
.stock-search { position: relative; color: var(--text-secondary); }
p { font-size: 12px; padding: 8px; }
.search-item { width: 100%; background: none; border: none; text-align: left; }
</style>
