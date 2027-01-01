<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { ledgerAPI } from '../api'
import { useRoute, useRouter } from 'vue-router'
import { useWorkspace } from '../../../app/workspace'
import { migrateJournal } from './account/migration'
import AccountView from './account/AccountView.vue'
import FundRealtime from './FundRealtime.vue'
import ExposureView from './exposure/ExposureView.vue'
import { formatPrice, formatUnits, formatStamp } from '../positions'
import LedgerEditor from './LedgerEditor.vue'

const route = useRoute()
const router = useRouter()
const workspace = useWorkspace()
const showFunds = computed(() => route.query.tab === 'funds')
const showAccount = computed(() => route.query.tab === 'account')
const transactions = ref(null)
const journalError = ref('')
const failures = new Map()
let loadId = 0
async function readJournal(next) {
  const id = ++loadId
  transactions.value = null
  journalError.value = failures.get(next?.id) || ''
  if (!next || journalError.value) return
  try {
    const { data } = await ledgerAPI.transactions(next.id)
    if (id !== loadId) return
    if (data.book.revision !== next.revision) journalError.value = '账本已变化，请重新加载'
    else transactions.value = data.transactions
  } catch (err) {
    if (id === loadId) journalError.value = message(err)
  }
}
async function writeJournal(target, action, entries, positions) {
  if (saving.value || target !== book.value || !transactions.value) return false
  saving.value = true
  try {
    const { data } = await ledgerAPI.write(target.id, { revision: target.revision, action, entries, positions })
    books.value = books.value.map(b => b.id === target.id ? data.book : b)
    book.value = data.book
    transactions.value = data.transactions
    report.value = null
    refresh()
    return true
  } catch (err) {
    error.value = message(err)
    return false
  } finally {
    saving.value = false
  }
}
function switchTab(tab) {
  router.replace({ name: 'assets', query: ['funds', 'account'].includes(tab) ? { tab } : {} })
  const next = tab === 'exposure'
  if (next !== penetrate.value) {
    penetrate.value = next
    refresh()
  }
}
const reload = ref(0)
const books = ref([])
const book = ref()
const editor = ref()
const report = ref()
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const penetrate = ref(false)
const kinds = { fund: '基金', stock: 'A 股', cash: '活期现金' }
const fmt = n => n == null ? '—' : n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const share = n => report.value?.total ? (100 * n / report.value.total).toFixed(1) + '%' : '—'
const rows = computed(() => report.value?.positions || book.value?.positions || [])
const groups = computed(() => Object.entries(kinds).map(([key, label]) => ({
  key, label, value: rows.value.filter(row => row.kind === key).reduce((sum, row) => sum + (row.value ?? 0), 0)
})))
const message = err => err.response?.data?.error || '请求失败，请重新加载'
let request
let index
let editingBook
let original
const hasQuotes = computed(() => book.value?.positions.some(row => row.kind !== 'cash'))
const polling = ref(false)
const delayed = ref(false)
const canPoll = computed(() => hasQuotes.value && !loading.value && !saving.value && !polling.value && !error.value)
function poll() {
  if (!document.hidden && canPoll.value) refresh(true)
}
// Wait a full quote cache lifetime after a completed valuation.
watch(canPoll, (ready, _, onCleanup) => {
  if (!ready) return
  const timer = setTimeout(poll, 60000)
  onCleanup(() => clearTimeout(timer))
})
onMounted(() => {
  load()
  document.addEventListener('visibilitychange', poll)
})
onUnmounted(() => {
  request?.abort()
  document.removeEventListener('visibilitychange', poll)
})

async function load() {
  error.value = ''
  request?.abort()
  loading.value = true
  try {
    saving.value = true
    const list = (await ledgerAPI.list()).data.items
    failures.clear()
    for (const [i, item] of list.entries()) {
      try {
        list[i] = await migrateJournal(localStorage, item, ledgerAPI.write)
      } catch (err) {
        failures.set(item.id, '旧流水迁移未完成，已保留本地记录。' + (err.response?.data?.error || err.message))
      }
    }
    books.value = list
    reload.value++
    select(books.value.find(b => b.id === book.value?.id) || books.value[0])
  } catch (err) {
    error.value = message(err)
    loading.value = false
  } finally {
    saving.value = false
  }
}

function select(next) {
  report.value = null
  book.value = next
  readJournal(next)
  penetrate.value = false
  refresh()
}
async function refresh(background = false) {
  request?.abort()
  error.value = ''
  delayed.value = false
  polling.value = background && !!book.value
  loading.value = !background && !!book.value
  if (!book.value) return
  request = new AbortController()
  const { signal } = request
  try {
    const { data } = await ledgerAPI.analyze(book.value.id, penetrate.value, signal)
    if (signal.aborted) return
    if (data.revision !== book.value.revision) {
      error.value = '账本已变化，请重新加载后再编辑'
      return
    }
    report.value = data
  } catch (err) {
    if (signal.aborted) return
    if (background) delayed.value = true
    else error.value = message(err)
  } finally {
    if (!signal.aborted) {
      loading.value = false
      polling.value = false
    }
  }
}
function edit(isBook, i = -1) {
  original = book.value
  editingBook = isBook
  index = i
  editor.value.open(isBook, i < 0 ? {} : isBook ? { name: book.value.name } : book.value.positions[i])
}
async function save(payload, done) {
  if (saving.value) return false
  request?.abort()
  loading.value = false
  polling.value = false
  saving.value = true
  try {
    const { data } = await ledgerAPI.save(payload)
    books.value = [...books.value.filter(b => b.id !== data.id), data].sort((a, b) => a.id - b.id)
    select(data)
    done?.()
    return true
  } catch (err) {
    error.value = message(err)
    done?.(error.value)
    return false
  } finally {
    saving.value = false
  }
}
function submit(draft, done) {
  if (editingBook) return save({ ...(index < 0 ? { positions: [] } : original), name: draft.name }, done)
  const positions = [...original.positions]
  positions[index < 0 ? positions.length : index] = draft
  save({ ...original, positions }, message => {
    if (!message && showFunds.value && draft.kind === 'fund') reload.value++
    done(message)
  })
}
function remove(i) {
  if (confirm('从当前账本移除「' + rows.value[i].name + '」？')) {
    save({ ...book.value, positions: book.value.positions.filter((_, j) => i !== j) })
  }
}
</script>

<template>
  <section class="ledger" :inert="saving">
    <header>
      <select v-if="book" :disabled="saving" aria-label="切换账本" :value="book.id" @change="select(books.find(b => b.id === +$event.target.value))">
        <option v-for="b in books" :key="b.id" :value="b.id">{{ b.name }}</option>
      </select>
      <button v-if="book" class="link" @click="edit(true, 0)">重命名</button>
      <button class="ui-btn" @click="edit(true)">新建账本</button>
      <template v-if="book">
        <button v-if="!showFunds" class="ui-btn" :disabled="loading" @click="refresh()">{{ loading ? '获取中…' : '刷新估值' }}</button>
        <button class="ui-btn ui-btn-primary" @click="edit(false)">＋ 添加资产</button>
      </template>
    </header>
    <p v-if="error" role="alert">{{ error }} <button class="link" @click="load">重新加载</button></p>
    <div v-if="!book && !error && !loading" class="ui-card empty">
      <h2>创建第一本资产账本</h2>
      <p>按投资目标分账管理基金、A 股和活期现金。账本保存在本机数据库。</p>
      <button class="ui-btn ui-btn-primary" @click="edit(true)">创建账本</button>
    </div>
    <template v-if="book">
      <div class="ui-card summary">
        <div>资产合计（元）<strong>{{ fmt(report?.total) }}</strong>
          持仓盈亏 <b :class="{ up: report?.profit > 0, down: report?.profit < 0 }">{{ fmt(report?.profit) }}</b>
        </div>
        <div class="mix">
          <div class="bar"><i v-for="g in groups" :key="g.key" :class="g.key" :style="{ width: report?.total ? share(g.value) : '0' }"></i></div>
          <div class="legend">
            <div v-for="g in groups" :key="g.key"><i :class="g.key"></i>{{ g.label }} {{ report ? share(g.value) : '—' }}
              <b>{{ fmt(report && g.value) }}</b>
            </div>
          </div>
        </div>
      </div>
      <p v-if="delayed" role="status">自动刷新失败，暂时显示上次估值，稍后自动重试。</p>
      <p v-if="report?.positions.some(r => r.source === '成本代替')" role="alert">部分报价缺失，合计及穿透金额含成本代替值。</p>
      <div class="ui-card detail">
        <header>
          <button :aria-pressed="!showFunds && !showAccount && !penetrate" @click="switchTab('detail')">资产明细</button>
          <button :aria-pressed="showAccount" @click="switchTab('account')">流水与收益</button>
          <button :aria-pressed="showFunds" @click="switchTab('funds')">基金估值与交易</button>
          <button :aria-pressed="!showFunds && !showAccount && penetrate" @click="switchTab('exposure')">资产穿透</button>
        </header>
        <p v-if="journalError" role="alert">{{ journalError }} <button class="link" @click="load">重新加载</button></p>
        <p v-if="(showFunds || showAccount) && !transactions">{{ journalError ? '流水暂不可用' : '正在读取交易流水…' }}</p>
        <AccountView v-else-if="showAccount" :key="book.id" :book="book" :transactions="transactions" :write="writeJournal" />
        <FundRealtime v-else-if="showFunds" :positions="report?.positions" :transactions="transactions" :write="writeJournal" :key="[book.id, reload].join('-')" :book="book" :save-book="save" @add="edit(false)" @refresh="refresh()" @view-detail="workspace.openFund" />
        <template v-else>
          <p v-if="!rows.length">点击「添加资产」录入第一笔持仓。</p>
          <template v-else-if="!penetrate">
            <div class="scroll"><table>
              <thead><tr><th>资产 / 代码</th><th>市值（元）</th><th v-if="hasQuotes">日涨跌幅</th><th>持仓盈亏</th><th>占比</th><th>单价 / 更新时间</th><th>数量或余额</th><th>单位成本</th><th>操作</th></tr></thead>
              <tbody><tr v-for="(row, i) in rows" :key="i">
                <th><RouterLink v-if="row.code" :to="'/' + row.kind + '/' + row.code">{{ row.name }}</RouterLink><span v-else>{{ row.name }}</span>
                  <small>{{ kinds[row.kind] }} {{ row.code }}</small></th>
                <td class="market-value">{{ fmt(row.value) }}</td>
                <td v-if="hasQuotes">
                  <span v-if="row.estimated" class="estimate-label">估</span>
                  <span v-if="row.change_pct != null" class="change" :class="{ up: row.change_pct > 0, down: row.change_pct < 0 }">
                    {{ row.change_pct > 0 ? '+' : '' }}{{ row.change_pct.toFixed(2) }}%
                  </span>
                  <span v-else>{{ loading && row.code ? '更新中…' : row.kind === 'fund' ? '待更新' : '—' }}</span>
                </td>
                <td :class="{ up: row.profit > 0, down: row.profit < 0 }">{{ fmt(row.profit) }}</td>
                <td>{{ share(row.value) }}</td>
                <td>{{ row.code ? formatPrice(row.price) : '—' }}
                  <small v-if="row.stamp">{{ formatStamp(row.stamp) }}</small>
                  <small v-else-if="row.source === '成本代替'">按成本暂计</small>
                </td>
                <td>{{ row.code ? formatUnits(row.units) : fmt(row.units) }}</td>
                <td>{{ row.code ? formatPrice(row.cost) : '—' }}</td>
                <td><button v-if="row.kind === 'fund'" class="link" @click="switchTab('funds')">估值与交易</button> <button class="link" @click="edit(false, i)">编辑</button> <button class="link" @click="remove(i)">移除</button></td>
              </tr></tbody>
            </table></div>
            <p><span v-if="hasQuotes">页面可见时每分钟刷新。A 股相对昨收，基金仅显示当前交易日涨跌幅，公布前标“估”。待更新时市值暂按最近净值或成本计算。</span>货币基金请按余额录入活期现金。行情可能延迟，盈亏按录入成本计算。</p>
          </template>
          <p v-else-if="loading">正在读取估值和基金披露…</p>
          <ExposureView v-else-if="report" :report="report" />
        </template>
      </div>
    </template>
  </section>
  <LedgerEditor ref="editor" @save="submit" />
</template>

<style scoped>
.ledger { display: grid; gap: 16px; grid-template-columns: minmax(0,1fr); font-size: 13px; font-variant-numeric: tabular-nums; }
header, .legend, .summary { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
select { max-width: 50%; font-size: 16px; font-weight: 650; background: var(--bg-surface); color: inherit; border: 1px solid var(--border-default); border-radius: 6px; padding: 6px; }
header > .link { margin-right: auto; }
.link, .detail header button { background: none; border: none; cursor: pointer; color: var(--accent); padding: 4px; font: inherit; }
.summary, .detail { padding: 20px; }
.summary, p, small { color: var(--text-secondary); }
strong { display: block; font-size: 28px; margin: 5px 0; color: var(--text-primary); }
.mix { flex: 1 1 420px; min-width: 0; }
.summary { gap: 6%; row-gap: 20px; }
.bar { display: flex; height: 10px; border-radius: 4px; overflow: hidden; background: var(--bg-muted); }
.fund { background: var(--accent); }
.stock { background: #8b73d8; }
.cash { background: #13a3a4; }
.legend { justify-content: space-between; margin-top: 12px; font-size: 12px; }
.legend i { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 5px; }
.legend b { display: block; margin-top: 5px; font-size: 15px; color: var(--text-primary); }
.empty { text-align: center; padding: 64px 20px; }
p { margin: 12px 0; line-height: 1.7; }
.detail header { border-bottom: 1px solid var(--border-default); margin-bottom: 14px; }
.detail header button { color: var(--text-secondary); font-weight: 600; padding-bottom: 12px; border-bottom: 2px solid transparent; font-size: 14px; }
.detail header button[aria-pressed=true] { color: var(--accent); border-color: currentColor; }
.scroll { overflow: auto; }
table { border-collapse: collapse; width: 100%; white-space: nowrap; line-height: 1.7; }
th, td { padding: 10px; text-align: right; border-bottom: 1px solid var(--border-subtle); }
th:first-child { text-align: left; position: sticky; left: 0; min-width: 112px; background: var(--bg-surface); max-width: 38vw; white-space: normal; overflow-wrap: anywhere; }
thead th, thead th:first-child { background: var(--bg-subtle); color: var(--text-secondary); font-size: 12px; }
a { color: inherit; text-decoration: none; }
tbody tr:hover > * { background: var(--bg-hover); }
tbody td { color: var(--text-secondary); }
.market-value { color: var(--text-primary); font-weight: 750; font-size: 17px; }
.change { display: inline-block; min-width: 76px; padding: 3px 8px; border-radius: 6px; text-align: center; font-size: 15px; font-weight: 700; background: var(--bg-muted); }
.estimate-label { font-size: 11px; margin-right: 4px; color: var(--text-secondary); }
.change.up { background: var(--up-soft); }
.change.down { background: var(--down-soft); }
tbody small { color: var(--text-tertiary); }
@media(max-width: 650px) {
  th, td { padding: 9px 5px; }
  th:first-child { max-width: 31vw; min-width: 88px; }
  .market-value { font-size: 15px; }
  .change { min-width: 66px; font-size: 13px; padding-inline: 4px; }
}
a:hover, small b { color: var(--accent); }
small { display: block; font-size: 12px; font-weight: 400; }
.up, [role=alert] { color: var(--up); }
.down { color: var(--down); }
@media(max-width: 650px) { .summary, .detail { padding: 12px; } }
</style>
