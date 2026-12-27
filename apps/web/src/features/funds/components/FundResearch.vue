<script setup>
import { computed, ref, watch } from 'vue'
import { fundAPI } from '../api'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'

const props = defineProps({ detail: { type: Object, required: true } })
const info = computed(() => props.detail.basic_info || {})

const tabItems = [
  { value: '0', label: '档案与费率' },
  { value: '1', label: '同类表现' },
  { value: '2', label: '披露持仓' },
  { value: '3', label: '分红与公告' },
  { value: '5', label: '法定披露' },
  { value: '4', label: '基金排行' }
]
const tabKey = ref('0')
const tab = computed(() => Number(tabKey.value))

const filings = computed(() => props.detail.regulatory)
const documentKind = ref('')
const docKinds = computed(() => [...new Set(filings.value?.documents.map(r => r.kind))])
const documents = computed(() =>
  (filings.value?.documents || []).filter(r => !documentKind.value || r.kind === documentKind.value)
)
const providers = { csrc: '证监会披露平台', ths: '同花顺', eastmoney: '天天基金' }
const pct = (value) => (value == null ? '—' : value + '%')
const feeLabels = {
  management: '管理费',
  custody: '托管费',
  sales_service: '销售服务费',
  subscription_max: '最高申购费',
  redemption_max: '最高赎回费'
}

const basicFields = computed(() => [
  { label: '基金类型', value: info.value.fund_type },
  { label: '成立日期', value: info.value.inception_date },
  { label: '基金管理人', value: info.value.company },
  { label: '基金托管人', value: info.value.custodian },
  { label: '份额规模', value: info.value.share_size },
  { label: '申购状态', value: props.detail.trading?.purchase },
  { label: '赎回状态', value: props.detail.trading?.redemption },
  {
    label: '最低申购',
    value: info.value.min_subscription_amount == null ? null : info.value.min_subscription_amount + ' 元'
  }
])

// 投资目标 / 策略 / 范围 二级 Tab（默认展开第一项，避免空标题留白）
const investmentEntries = computed(() =>
  Object.entries(props.detail.investment || {}).filter(([, text]) => text)
)
const activeInvestment = ref('')
watch(
  investmentEntries,
  (entries) => {
    if (!entries.length) {
      activeInvestment.value = ''
    } else if (!entries.some(([label]) => label === activeInvestment.value)) {
      activeInvestment.value = entries[0][0]
    }
  },
  { immediate: true }
)
const activeInvestmentText = computed(() => {
  const hit = investmentEntries.value.find(([label]) => label === activeInvestment.value)
  return hit ? hit[1] : ''
})

const periods = {
  '1_week_return': '近一周',
  '1_month_return': '近一月',
  '3_month_return': '近三月',
  '6_month_return': '近半年',
  '1_year_return': '近一年',
  '2_year_return': '近两年',
  '3_year_return': '近三年',
  '5_year_return': '近五年',
  ytd_return: '今年以来',
  since_inception_return: '成立以来'
}
const group = ref('trailing')
const returns = computed(() => {
  const rows = props.detail.peer_performance?.[group.value] || {}
  const keys = group.value === 'trailing' ? Object.keys(periods) : Object.keys(rows).sort().reverse()
  return keys.filter((k) => rows[k]).map((k) => ({ period: periods[k] || k, ...rows[k] }))
})

const report = ref(props.detail.portfolio)
const dates = computed(
  () => props.detail.portfolio?.available_dates || [props.detail.portfolio?.report_date].filter(Boolean)
)
const waiting = ref(false)
const customDate = ref('')
const positions = computed(() =>
  Object.entries({
    stock_codes: '股票',
    bond_codes: '债券',
    fund_codes: '基金',
    industry_weights: '行业'
  }).flatMap(([key, kind]) => (report.value?.[key] || []).map((row) => ({ ...row, kind })))
)

async function loadReport(date) {
  if (!date || waiting.value) return
  waiting.value = true
  try {
    report.value =
      date === props.detail.portfolio?.report_date
        ? props.detail.portfolio
        : (await fundAPI.getHoldings(info.value.fund_code, date)).data
  } catch {
    report.value = null
  } finally {
    waiting.value = false
  }
}

const category = ref('gp')
const period = ref('1y')
const sortFields = { '1m': '近一月', '3m': '近三月', '6m': '近半年', '1y': '近一年', '3y': '近三年' }
const board = ref(null)
const busy = ref(false)
const error = ref(false)

async function loadPage(page = 1, reset = false) {
  if (busy.value) return
  busy.value = true
  error.value = false
  if (reset) board.value = null
  try {
    board.value = (
      await fundAPI.getRankings({
        category: category.value,
        period: period.value,
        page,
        page_size: 20,
        source: board.value?.source || 'auto'
      })
    ).data
  } catch {
    error.value = true
  } finally {
    busy.value = false
  }
}

watch(tabKey, (val) => {
  if (val === '4' && !board.value) loadPage()
})

const returnClass = (val) => {
  const n = Number(val)
  if (!Number.isFinite(n) || n === 0) return ''
  return n > 0 ? 'ui-text-up' : 'ui-text-down'
}

const source = computed(() => {
  const s = props.detail._data_source?.sections || {}
  return providers[
    [s.basic_info, s.peer_performance, report.value?.source, s.announcements, board.value?.source, s.regulatory][tab.value]
  ]
})
</script>

<template>
  <section class="research ui-card">
    <header class="research-header">
      <SegmentedControl
        v-model="tabKey"
        :items="tabItems"
        aria-label="基金资料切换"
        size="sm"
      />
      <span v-if="source" class="source-meta">
        {{ tab === 3 ? '公告' : tab === 0 ? '档案' : '来源' }} · {{ source }}
      </span>
    </header>

    <div class="research-body">
      <div v-if="detail._data_source?.used === 'cache'" class="cache-notice">
        当前显示缓存快照 · <span class="tabular-nums">{{ detail._snapshot?.captured_at }}</span>
      </div>

      <!-- Tab 0: 档案与费率（60% 基础信息 + 40% 浅灰费率面板 + 投资策略二级 Tab） -->
      <template v-if="tab === 0">
        <div class="archive-grid">
          <div class="archive-left">
            <h4 class="archive-fullname">{{ info.full_name || info.fund_name || '--' }}</h4>
            <dl class="kv-grid">
              <div v-for="item in basicFields" :key="item.label" class="kv-item">
                <dt>{{ item.label }}</dt>
                <dd class="tabular-nums">{{ item.value ?? '—' }}</dd>
              </div>
            </dl>
            <div class="benchmark-row">
              <span class="bm-label">业绩基准</span>
              <span class="bm-value">{{ info.benchmark || '—' }}</span>
            </div>
          </div>

          <aside class="fees-panel">
            <div class="fees-title">费率结构</div>
            <dl class="fees-list">
              <div v-for="(label, key) in feeLabels" :key="key" class="fee-row">
                <dt>{{ label }}</dt>
                <dd class="tabular-nums">{{ pct(detail.fees_pct?.[key]) }}</dd>
              </div>
            </dl>
          </aside>
        </div>

        <div v-if="investmentEntries.length" class="investment-panel">
          <div class="inv-tabs" role="tablist">
            <button
              v-for="[label] in investmentEntries"
              :key="label"
              type="button"
              role="tab"
              class="inv-tab"
              :class="{ active: activeInvestment === label }"
              :aria-selected="activeInvestment === label"
              @click="activeInvestment = label"
            >
              {{ label }}
            </button>
          </div>
          <p class="inv-text">{{ activeInvestmentText }}</p>
        </div>
      </template>

      <!-- Tab 1: 同类表现 -->
      <template v-else-if="tab === 1">
        <div class="toolbar-row">
          <select v-model="group" class="ff-select" aria-label="业绩区间">
            <option value="trailing">阶段收益</option>
            <option value="year">年度收益</option>
            <option value="quarter">季度收益</option>
          </select>
        </div>
        <div v-if="returns.length" class="table-scroll">
          <table class="ui-data-table">
            <thead>
              <tr>
                <th>区间 / 截止日</th>
                <th class="text-right">本基金</th>
                <th class="text-right">同类平均</th>
                <th class="text-right">同类排名</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in returns" :key="r.period">
                <td>{{ r.period }}</td>
                <td class="text-right" :class="returnClass(r.return_pct)">{{ pct(r.return_pct) }}</td>
                <td class="text-right">{{ pct(r.peer_avg_pct) }}</td>
                <td class="text-right">{{ r.rank ? `${r.rank} / ${r.total}` : '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty-tip">暂无同类数据</p>
      </template>

      <!-- Tab 2: 披露持仓 -->
      <template v-else-if="tab === 2">
        <div class="toolbar-row">
          <select
            v-if="dates.length > 1"
            class="ff-select"
            aria-label="报告期"
            :disabled="waiting"
            @change="loadReport($event.target.value)"
          >
            <option v-for="date in dates" :key="date" :value="date">{{ date }}</option>
          </select>
          <template v-if="dates.length <= 1">
            <input v-model="customDate" class="ff-select" aria-label="指定持仓报告期" type="date" :disabled="waiting" />
            <button type="button" class="ui-btn" :disabled="waiting || !customDate" @click="loadReport(customDate)">
              查询历史
            </button>
          </template>
          <span v-if="waiting" class="meta-tip">正在加载披露数据…</span>
          <span v-else-if="report?.report_date" class="meta-tip tabular-nums">
            报告期 {{ report.report_date }}
            <template v-if="report.cached"> · 本地披露存档</template>
            <template v-if="report.allocation?.net_assets_100m_cny != null">
              · 净资产 {{ report.allocation.net_assets_100m_cny }} 亿元
            </template>
            <template v-if="report.top10_stock_pct != null"> · 前十大股票合计 {{ pct(report.top10_stock_pct) }}</template>
          </span>
        </div>
        <div v-if="!waiting && positions.length" class="table-scroll">
          <table class="ui-data-table">
            <thead>
              <tr>
                <th>类别</th>
                <th>代码</th>
                <th>名称</th>
                <th class="text-right">占净值</th>
                <th class="text-right">占比变动（百分点）</th>
                <th class="text-right">市值（万元）</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(r, i) in positions" :key="i">
                <td><span class="ui-tag">{{ r.kind }}</span></td>
                <td>{{ r.code || '—' }}</td>
                <td>{{ r.name }}</td>
                <td class="text-right">{{ pct(r.ratio) }}</td>
                <td class="text-right">{{ r.change_pct_points ?? '—' }}</td>
                <td class="text-right">{{ r.market_value_10k_cny ?? '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else-if="!waiting" class="empty-tip">该期暂无可用持仓</p>
      </template>

      <!-- Tab 3: 分红与公告 -->
      <template v-else-if="tab === 3">
        <div class="notice-block">
          <h4 class="archive-fullname">{{ info.dividend_summary || '分红与拆分' }}</h4>
          <div v-if="detail.dividends?.length || detail.splits?.length" class="event-list">
            <div v-for="r in detail.dividends" :key="r.ex_date" class="event-row tabular-nums">
              <span class="event-date">{{ r.ex_date }}</span>
              <span>每 10 份派 {{ r.cash_per_10 }} 元</span>
              <span class="ui-text-muted">{{ r.payment_date }} 发放</span>
            </div>
            <div v-for="r in detail.splits" :key="r.date" class="event-row tabular-nums">
              <span class="event-date">{{ r.date }}</span>
              <span>{{ r.kind }}</span>
              <span class="ui-text-muted">{{ r.ratio }}</span>
            </div>
          </div>
          <div v-if="detail.announcements?.length" class="announcement-list">
            <a
              v-for="r in detail.announcements"
              :key="r.url"
              :href="r.url"
              target="_blank"
              rel="noopener noreferrer"
              class="announcement-item"
            >
              <span class="event-date tabular-nums">{{ r.date }}</span>
              <span class="ann-title">{{ r.title }}</span>
            </a>
          </div>
          <p v-else class="empty-tip">暂无公告</p>
        </div>
      </template>

      <template v-else-if="tab === 5">
        <template v-if="filings">
          <div class="toolbar-row">
            <a class="fund-link" :href="filings.url" target="_blank" rel="noopener noreferrer">
              {{ filings.basic_info.fund_name }} · 查看披露页 ↗
            </a>
            <span class="meta-tip">主代码 {{ filings.primary_code }} · {{ filings.operation }} · 合同生效 {{ filings.contract_date || '—' }}</span>
          </div>
          <div v-if="filings.recent.length" class="table-scroll">
            <table class="ui-data-table">
              <thead>
                <tr>
                  <th>估值日</th>
                  <template v-if="filings.basic_info.is_hb">
                    <th>万份收益（元）</th><th>七日年化</th>
                  </template>
                  <template v-else>
                    <th>披露单位净值</th><th>披露累计净值</th><th>历史序列净值</th><th>历史值 − 披露值</th>
                  </template>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in filings.recent" :key="r.date">
                  <td>{{ r.date }}</td>
                  <template v-if="filings.basic_info.is_hb">
                    <td>{{ r.income_per_10k ?? '—' }}</td><td>{{ pct(r.annualized_7d_pct) }}</td>
                  </template>
                  <template v-else>
                    <td>{{ r.net_worth }}</td><td>{{ r.cumulative_nav ?? '—' }}</td>
                    <td>{{ r.history_net_worth ?? '—' }}</td><td>{{ r.difference ?? '—' }}</td>
                  </template>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="toolbar-row filing-filter">
            <select v-model="documentKind" class="ff-select" aria-label="披露文件类型">
              <option value="">全部文件</option>
              <option v-for="kind in docKinds" :key="kind" :value="kind">{{ kind }}</option>
            </select>
            <span class="meta-tip">披露页收录 {{ documents.length }} 份 · 点击标题打开 PDF 原文</span>
          </div>
          <div class="announcement-list filing-list">
            <a v-for="r in documents" :key="r.url" :href="r.url" class="announcement-item"
              target="_blank" rel="noopener noreferrer">
              <span class="event-date tabular-nums">{{ r.date }}</span>
              <span class="ui-tag">{{ r.kind }}</span>
              <span class="ann-title" :title="r.title">{{ r.title }}</span>
            </a>
          </div>
        </template>
        <p v-else class="empty-tip">暂无可核验的法定披露数据</p>
      </template>

      <!-- Tab 4: 基金排行 -->
      <template v-else>
        <div class="toolbar-row">
          <select v-model="category" class="ff-select" :disabled="busy" aria-label="排行类别" @change="loadPage(1, true)">
            <option
              v-for="(label, key) in {
                gp: '股票型',
                hh: '混合型',
                zq: '债券型',
                zs: '指数型',
                qdii: 'QDII',
                fof: 'FOF'
              }"
              :key="key"
              :value="key"
            >
              {{ label }}
            </option>
          </select>
          <select v-model="period" class="ff-select" :disabled="busy" aria-label="排行周期" @change="loadPage(1, true)">
            <option v-for="(label, key) in sortFields" :key="key" :value="key">{{ label }}</option>
          </select>
          <div v-if="board" class="pager-inline">
            <button type="button" class="ui-btn" :disabled="busy || board.page === 1" @click="loadPage(board.page - 1)">
              上一页
            </button>
            <span class="meta-tip tabular-nums">第 {{ board.page }} 页 · 共 {{ board.total_count }} 只</span>
            <button
              type="button"
              class="ui-btn"
              :disabled="busy || board.page * board.page_size >= board.total_count"
              @click="loadPage(board.page + 1)"
            >
              下一页
            </button>
          </div>
          <span v-if="busy" class="meta-tip">加载中…</span>
          <span v-if="error" class="meta-tip ui-text-up">该页暂不可用</span>
        </div>
        <div v-if="board" class="table-scroll">
          <table class="ui-data-table">
            <thead>
              <tr>
                <th>排名</th>
                <th>基金</th>
                <th>净值日</th>
                <th class="text-right">单位净值</th>
                <th class="text-right">{{ sortFields[period] }}收益</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in board.data" :key="r.code">
                <td>{{ r.rank }}</td>
                <td>
                  <router-link :to="'/fund/' + r.code" class="fund-link">
                    <span class="fund-link-code">{{ r.code }}</span>
                    <span>{{ r.name }}</span>
                  </router-link>
                </td>
                <td>{{ r.navDate }}</td>
                <td class="text-right">{{ r.nav ?? '—' }}</td>
                <td class="text-right" :class="returnClass(r['return' + period])">{{ pct(r['return' + period]) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.research-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--border-subtle);
  flex-wrap: wrap;
}

.source-meta {
  font-size: 11.5px;
  color: var(--text-tertiary);
}

.research-body {
  padding: 16px 18px;
}

.cache-notice {
  margin-bottom: 12px;
  padding: 7px 12px;
  border-radius: var(--radius-md);
  background: var(--warning-soft);
  border: 1px solid var(--warning-border);
  color: var(--warning);
  font-size: 12px;
}

/* 档案与费率 60/40 双栏 */
.archive-grid {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(240px, 2fr);
  gap: 20px;
  align-items: start;
}

.archive-fullname {
  margin: 0 0 12px;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text-primary);
}

.kv-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 24px;
}

.kv-item {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 7px;
  border-bottom: 1px solid var(--border-subtle);
}

.kv-item dt {
  font-size: 12.5px;
  color: var(--text-tertiary);
  white-space: nowrap;
}

.kv-item dd {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-primary);
  text-align: right;
  overflow: hidden;
  text-overflow: ellipsis;
}

.benchmark-row {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-top: 12px;
  font-size: 12.5px;
}

.bm-label {
  color: var(--text-tertiary);
  white-space: nowrap;
}

.bm-value {
  color: var(--text-secondary);
  line-height: 1.5;
}

.fees-panel {
  background: var(--bg-subtle);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  padding: 14px 16px;
}

.fees-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 10px;
}

.fees-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.fee-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
}

.fee-row dt {
  color: var(--text-secondary);
}

.fee-row dd {
  font-weight: 600;
  color: var(--text-primary);
}

/* 投资目标 / 策略 / 范围 二级 Tab */
.investment-panel {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--border-subtle);
}

.inv-tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--border-subtle);
}

.inv-tab {
  position: relative;
  border: none;
  background: transparent;
  padding: 6px 12px 8px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
  cursor: pointer;
  transition: color 0.14s ease;
}

.inv-tab:hover {
  color: var(--text-primary);
}

.inv-tab.active {
  color: var(--accent);
  font-weight: 600;
}

.inv-tab.active::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  background: var(--accent);
  border-radius: 2px 2px 0 0;
}

.inv-text {
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
  white-space: pre-line;
  max-height: 132px;
  overflow-y: auto;
}

/* 工具栏与表格 */
.toolbar-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.pager-inline {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.ff-select {
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--border-default);
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
  color: var(--text-primary);
  font-size: 12.5px;
}

.ff-select:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-soft);
}

.meta-tip {
  font-size: 12px;
  color: var(--text-tertiary);
}

.table-scroll {
  max-height: 300px;
  overflow: auto;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-md);
}

.empty-tip {
  padding: 28px 0;
  text-align: center;
  color: var(--text-tertiary);
  font-size: 13px;
}

.filing-filter { margin-top: 16px; }
.filing-list { max-height: 280px; overflow: auto; }
.filing-list .ui-tag { flex-shrink: 0; }
.event-list,
.announcement-list {
  display: flex;
  flex-direction: column;
}

.event-row,
.announcement-item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 9px 4px;
  border-bottom: 1px solid var(--border-subtle);
  font-size: 13px;
  color: var(--text-primary);
  text-decoration: none;
}

.announcement-item:hover .ann-title {
  color: var(--accent);
}

.event-date {
  font-size: 12px;
  color: var(--text-tertiary);
  flex-shrink: 0;
}

.ann-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fund-link {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--text-primary);
  text-decoration: none;
}

.fund-link:hover {
  color: var(--accent);
}

.fund-link-code {
  color: var(--accent);
  font-weight: 600;
}

@media (max-width: 900px) {
  .archive-grid {
    grid-template-columns: 1fr;
  }
  .kv-grid {
    grid-template-columns: 1fr;
  }
}
</style>
