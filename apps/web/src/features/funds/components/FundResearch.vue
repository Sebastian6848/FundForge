<script setup>
import { externalLink } from '../../../shared/content'
import { computed, ref, watch } from 'vue'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'

const props = defineProps({ detail: { type: Object, required: true } })
const info = computed(() => props.detail.basic_info || {})

const tabItems = [
  { value: 'basic_info', label: '档案与费率' },
  { value: 'announcements', label: '分红与公告' },
  { value: 'regulatory', label: '法定披露' }
]
const tabKey = ref('basic_info')

const filings = computed(() => props.detail.regulatory)
const documentKind = ref('')
const docKinds = computed(() => [...new Set(filings.value?.documents?.map(r => r.kind))])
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
  Object.entries(props.detail.investment || {}).filter(([, text]) => typeof text === 'string' && text.trim())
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
const paragraphs = computed(() => {
  const text = investmentEntries.value.find(([label]) => label === activeInvestment.value)?.[1] || ''
  return text.split(/\r?\n|\r|(?<=[；。])(?=（\d+）|\d+、)/u)
    .map(line => line.trim()).filter(Boolean)
})
const source = computed(() => providers[props.detail._data_source?.sections?.[tabKey.value]])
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
        来源 · {{ source }}
      </span>
    </header>

    <div class="research-body">
      <div v-if="detail._data_source?.used === 'cache'" class="cache-notice">
        当前显示缓存快照 · <span class="tabular-nums">{{ detail._snapshot?.captured_at }}</span>
      </div>

      <!-- Tab 0: 档案与费率（60% 基础信息 + 40% 浅灰费率面板 + 投资策略二级 Tab） -->
      <template v-if="tabKey === 'basic_info'">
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
          <div :key="activeInvestment" class="inv-text">
            <p v-for="(line, index) in paragraphs" :key="index">{{ line }}</p>
          </div>
        </div>
      </template>

      <template v-else-if="tabKey === 'announcements'">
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
              :href="externalLink(r.url)"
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

      <template v-else-if="tabKey === 'regulatory'">
        <template v-if="filings?.documents?.length">
          <div class="toolbar-row">
            <select v-model="documentKind" class="ff-select" aria-label="披露文件类型">
              <option value="">全部文件</option>
              <option v-for="kind in docKinds" :key="kind" :value="kind">{{ kind }}</option>
            </select>
            <span class="meta-tip">披露页收录 {{ documents.length }} 份 · 点击标题打开 PDF 原文</span>
          </div>
          <div class="announcement-list filing-list">
            <a v-for="r in documents" :key="r.url" :href="externalLink(r.url)" class="announcement-item"
              target="_blank" rel="noopener noreferrer">
              <span class="event-date tabular-nums">{{ r.date }}</span>
              <span class="ui-tag">{{ r.kind }}</span>
              <span class="ann-title" :title="r.title">{{ r.title }}</span>
            </a>
          </div>
        </template>
        <p v-else class="empty-tip">暂无法定披露公告</p>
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
  flex-wrap: wrap;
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
  max-height: 300px;
  overflow-y: auto;
  padding: 4px 12px 8px;
  color: var(--text-primary);
  font-size: 14px;
  line-height: 1.9;
  overflow-wrap: anywhere;
}
.inv-text p {
  margin: 0;
  text-indent: 2em;
}
.inv-text p + p { margin-top: 0.65em; }

/* 工具栏与表格 */
.toolbar-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 12px;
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

.empty-tip {
  padding: 28px 0;
  text-align: center;
  color: var(--text-tertiary);
  font-size: 13px;
}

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

@media (max-width: 900px) {
  .filing-list .announcement-item {
    display: grid;
    grid-template-columns: auto 1fr;
    justify-items: start;
  }
  .filing-list .ann-title {
    grid-column: 1 / -1;
    white-space: normal;
  }
  .inv-text { padding-inline: 0; }
  .archive-grid {
    grid-template-columns: 1fr;
  }
  .kv-grid {
    grid-template-columns: 1fr;
  }
}
</style>
