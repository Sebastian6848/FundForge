<script setup>
import { computed, ref, watch, onUnmounted } from 'vue'
import VChart from 'vue-echarts'
import { ledgerAPI } from '../../api'
import { tradingDate } from '../../../../shared/dates'
import { formatPrice, formatUnits } from '../../positions'

const props = defineProps({ book: Object, transactions: Array, write: Function })
const result = ref()
const opening = ref('')
const loading = ref(false)
const error = ref('')
const mode = ref('nav')
const types = { deposit: '入金', withdraw: '出金', dividend: '现金分红', buy: '买入', sell: '卖出', transfer: '持仓调整' }
const statuses = { pending: '待结算', cancelled: '已撤单', settled: '已结算' }
const labels = { nav: '单位净值', value: '账户市值（元）' }
const percent = n => n == null ? '—' : formatUnits(n) + '%'
const option = computed(() => ({
  tooltip: { trigger: 'axis', valueFormatter: mode.value === 'nav' ? formatPrice : formatUnits },
  color: ['#367ce8'],
  grid: { left: 8, right: 16, bottom: 10, top: 22, containLabel: true },
  xAxis: { type: 'category', boundaryGap: false, data: result.value.series.map(p => p.date) },
  yAxis: { type: 'value', scale: true, splitLine: { lineStyle: { opacity: 0.2 } } },
  series: [{ type: 'line', name: labels[mode.value], showSymbol: result.value.series.length < 20,
    data: result.value.series.map(p => p[mode.value]), areaStyle: { opacity: 0.07 } }]
}))
let controller
async function calculate(refresh = 1) {
  controller?.abort()
  controller = new AbortController()
  const { signal } = controller
  loading.value = true
  error.value = ''
  try {
    const { data } = await ledgerAPI.performance(props.book.id, { opening_date: opening.value, refresh }, signal)
    if (signal.aborted) return
    if (data.revision !== props.book.revision) {
      error.value = '账本已变化，请重新加载'
      return
    }
    result.value = data
    opening.value = data.opening_date || ''
  } catch (err) {
    if (!signal.aborted) error.value = err.response?.data?.error || '暂时无法读取历史估值，请稍后重试'
  } finally {
    if (!signal.aborted) loading.value = false
  }
}
watch(() => props.book.revision, () => {
  result.value = null
  opening.value = ''
  calculate(0)
}, { immediate: true })
onUnmounted(() => controller?.abort())

const form = ref()
const cash = computed(() => ['deposit', 'withdraw', 'dividend'].includes(form.value?.type))
function start() {
  form.value = { type: 'deposit', tradeDate: tradingDate(), kind: 'fund', fee: 0, cashAccount: '', name: '', code: '' }
}
async function record() {
  const f = form.value
  const entry = { id: 'txn_' + Date.now() + '_' + Math.random().toString(36).slice(2),
    tradeDate: f.tradeDate, type: f.type, fundName: f.name, kind: cash.value ? 'cash' : f.kind,
    [f.type === 'sell' ? 'share' : 'amount']: f.input }
  if (!cash.value) Object.assign(entry, { fundCode: f.code, fee: f.fee, cashAccount: f.cashAccount, nav: f.nav })
  if (await props.write(props.book, 'record', [entry])) form.value = null
}
</script>

<template>
  <div class="account">
    <div class="line">
      <h3>账户表现</h3>
      <button class="ui-btn" :disabled="loading" @click="calculate()">{{ loading ? '计算中…' : '刷新收益' }}</button>
      <button class="ui-btn ui-btn-primary" @click="start">＋ 记一笔</button>
    </div>
    <form v-if="form" @submit.prevent="record">
      <label>交易日<input required type="date" v-model="form.tradeDate" :max="tradingDate()"></label>
      <label>类型<select v-model="form.type" @change="form.name = ''; form.input = null">
        <option v-for="k in ['deposit','withdraw','dividend','buy','sell']" :key="k" :value="k">{{ types[k] }}</option>
      </select></label>
      <template v-if="!cash">
        <label>品种<select v-model="form.kind"><option value="fund">基金</option><option value="stock">A 股</option></select></label>
        <label>代码<input v-model.trim="form.code" required pattern="[0-9]{6}" maxlength="6" placeholder="六位代码"></label>
        <label>成交单价<input v-model.number="form.nav" required type="number" min="0.00000001" step="any"></label>
      </template>
      <label>{{ cash ? '现金账户' : '资产名称' }}<input v-model.trim="form.name" :required="cash" :list="cash ? 'wallets' : undefined" maxlength="40"></label>
      <label>{{ form.type === 'sell' ? '卖出数量' : '金额（元，不含费用）' }}<input v-model.number="form.input" required type="number" min="0.00000001" step="any"></label>
      <template v-if="!cash">
        <label>费用（元）<input v-model.number="form.fee" required min="0" step="any" type="number"></label>
        <label>结算账户<input v-model.trim="form.cashAccount" list="wallets" placeholder="留空按外部资金" maxlength="40"></label>
      </template>
      <datalist id="wallets"><option v-for="p in book.positions.filter(p => p.kind === 'cash')" :key="p.name" :value="p.name" /></datalist>
      <button class="ui-btn ui-btn-primary">确认记账</button>
      <button type="button" class="ui-btn" @click="form = null">取消</button>
      <small>仅录入已成交流水，保存会同步调整持仓。买卖指定现金账户后属于内部交易，分红计入收益。</small>
    </form>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="result?.status === 'empty'">暂无已结算流水或持仓。可从一笔入金或买入开始记账。</p>
    <div v-if="result && Object.keys(result.opening).length">
      <p>首笔流水前的推算余额 · {{ Object.entries(result.opening).map(([k,v]) => k + ' ' + formatUnits(v)).join('，') }}</p>
      <label>确认期初估值日 <input type="date" v-model="opening" :max="result.first_trade || tradingDate()"></label>
      <button class="ui-btn" :disabled="!opening || loading" @click="calculate()">按此日期计算</button>
      <p>请选择早于首笔流水且持仓均有报价的日期。仅在上述余额与当时持仓相符时计算。</p>
    </div>
    <template v-if="result?.status === 'ok'">
      <p>{{ result.series[0].date }} 至 {{ result.as_of }} · {{ result.series.length }} 个估值日 {{ result.cached ? '· 上次计算结果' : '' }}</p>
      <div class="metrics">
        <div>累计收益（元）<strong>{{ formatUnits(result.profit) }}</strong></div>
        <div>时间加权 TWR<strong>{{ percent(result.twr) }}</strong></div>
        <div>资金加权年化 XIRR<strong>{{ percent(result.xirr) }}</strong></div>
        <div>最大回撤<strong>{{ percent(result.risk?.max_drawdown) }}</strong></div>
        <div>年化波动率<strong>{{ percent(result.risk?.volatility) }}</strong></div>
        <div>夏普比率<strong>{{ formatUnits(result.risk?.sharpe_ratio) }}</strong></div>
        <div>单期 VaR 95%<strong>{{ percent(result.tail?.var) }}</strong></div>
        <div>单期 CVaR 95%<strong>{{ percent(result.tail?.cvar) }}</strong></div>
      </div>
      <div class="line"><button v-for="(label, key) in labels" :key="key" class="ui-btn" :aria-pressed="key === mode" @click="mode = key">{{ label }}</button></div>
      <VChart class="chart" autoresize :option="option" />
      <p>按收盘外部净流入调整收益。股票用不复权收盘价，基金用单位净值，分红需单独记账。风险基于净值，按每年 252 期、无风险利率 2% 计算。</p>
      <p v-for="note in result.warnings" :key="note">{{ note }}</p>
      <h3>持仓盈亏与风险贡献</h3>
      <div class="scroll"><table>
        <thead><tr><th>资产</th><th>期末市值（元）</th><th>累计损益（元）</th><th>波动贡献（百分点）</th><th>风险占比</th></tr></thead>
        <tbody><tr v-for="row in result.contributions" :key="row.asset">
          <td>{{ row.asset.replace(/^fund:/, '基金 ').replace(/^stock:/, 'A 股 ').replace(/^cash:/, '现金 ') }}</td>
          <td>{{ formatUnits(row.ending_value) }}</td><td>{{ formatUnits(row.profit) }}</td>
          <td>{{ formatUnits(row.volatility_component) }}</td><td>{{ percent(row.risk_share) }}</td>
        </tr></tbody>
      </table></div>
      <p>按实际持仓计算，含已清仓资产。负贡献表示抵消了部分组合波动。现金分红归入收款账户。</p>
      <details><summary>查看账户净值明细</summary>
        <div class="scroll"><table><thead><tr><th>日期</th><th>市值（元）</th><th>净流入</th><th>单位净值</th><th>区间收益率</th></tr></thead>
          <tbody><tr v-for="p in [...result.series].reverse()" :key="p.date"><td>{{ p.date }}</td><td>{{ formatUnits(p.value) }}</td><td>{{ formatUnits(p.flow) }}</td><td>{{ formatPrice(p.nav) }}</td><td>{{ percent(p.return_pct) }}</td></tr></tbody>
        </table></div>
      </details>
    </template>
    <h3>交易流水 · {{ transactions.length }}</h3>
    <div v-if="transactions.length" class="scroll"><table>
      <thead><tr><th>交易日</th><th>资产</th><th>类型</th><th>金额（元）</th><th>数量</th><th>单价</th><th>费用</th><th>结算账户</th><th>状态</th></tr></thead>
      <tbody><tr v-for="t in transactions" :key="t.id">
        <td>{{ t.tradeDate }}</td><td>{{ t.fundName }} {{ t.fundCode }} {{ t.kind === 'stock' ? 'A 股' : t.kind === 'fund' ? '基金' : '' }}</td>
        <td>{{ types[t.type] }}</td>
        <td v-if="t.changes" colspan="5">{{ Object.entries(t.changes).map(([k,v]) => k + ' ' + formatUnits(v)).join('，') }}</td>
        <template v-else>
          <td>{{ formatUnits(t.amount) }}</td><td>{{ formatUnits(t.share) }}</td><td>{{ formatPrice(t.nav) }}</td>
          <td>{{ formatUnits(t.fee) }}</td><td>{{ t.cashAccount || (t.kind === 'cash' ? t.fundName : '外部资金') }}</td>
        </template>
        <td>{{ statuses[t.status] }} <button v-if="t.status === 'pending'" class="ui-btn" @click="write(book, 'cancel', [{ id: t.id }])">撤单</button></td>
      </tr></tbody>
    </table></div>
  </div>
</template>

<style scoped>
.account { min-width: 0; }
.line, form { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
h3 { font-size: 15px; margin: 14px auto 14px 0; }
.metrics, form { display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(min(155px, 100%), 1fr)); background: var(--bg-subtle); padding: 16px; border-radius: 10px; margin: 12px 0; align-items: end; }
strong { display: block; font-size: 20px; color: var(--text-primary); margin-top: 5px; }
label, p, small, th, .metrics { color: var(--text-secondary); line-height: 1.65; }
input, select { border: 1px solid var(--border-default); color: inherit; background: var(--bg-surface); padding: 7px; border-radius: 6px; max-width: 100%; box-sizing: border-box; }
form input, form select { display: block; width: 100%; }
small { grid-column: 1/-1; }
.chart { height: 240px; width: 100%; }
.scroll { overflow: auto; max-height: 380px; }
table { width: 100%; border-collapse: collapse; white-space: nowrap; }
td, th { text-align: right; padding: 10px; border-bottom: 1px solid var(--border-subtle); }
td:first-child, th:first-child { text-align: left; }
th { position: sticky; top: 0; background: var(--bg-subtle); }
summary, [aria-pressed=true] { color: var(--accent); cursor: pointer; }
[role=alert] { color: var(--up); }
</style>
