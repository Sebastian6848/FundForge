<template>
  <div class="equity">
    <section id="stock-panel-quote" class="ui-card quote-panel">
      <div class="row">
        <div class="identity">
          <h2>{{ q.name || profile.name || displayCode(code) }}</h2>
          <span class="ticker">{{ displayCode(quote.response.value?.symbol || code) }}</span>
          <span class="ui-tag">{{ exchange }}</span>
          <span v-if="q.board && q.board !== exchange" class="ui-tag">{{ q.board }}</span>
          <span v-if="profile.industry" class="industry">{{ profile.industry }}</span>
        </div>
        <button class="ui-btn" @click="refresh++" :disabled="quote.pending.value">
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
          >
            <path d="M21 3v6h-6M3 21v-6h6M20 9a8.5 8.5 0 0 0-16-2M4 15a8.5 8.5 0 0 0 16 2" /></svg
          >{{ quote.pending.value ? '更新中' : '刷新' }}
        </button>
      </div>
      <DataStatus :resource="quote" />
      <div class="quote-body" v-if="q.price">
        <div>
          <div class="last" :class="tone(q.changePercent)">
            <strong>{{ price(q.price) }}</strong><b>{{ signed(q.change) }}</b
            ><b>{{ q.changePercent > 0 ? '+' : '' }}{{ pct(q.changePercent) }}</b>
          </div>
          <div class="meta">
            {{ q.currency }} · {{ source(quote.response.value.source) }} · {{ kind }}
            {{ q.as_of?.replace('T', ' ') }}
          </div>
        </div>
        <dl class="snapshot">
          <div v-for="[label, value] of snapshot" :key="label">
            <dt>{{ label }}</dt>
            <dd>{{ value }}</dd>
          </div>
        </dl>
      </div>
    </section>
    <div class="split">
      <PriceChart :previous="q.prevClose" :key="code" :code="code" :refresh="refresh" />
      <section class="ui-card valuations">
        <div class="row">
          <h3>估值指标</h3>
          <span class="meta">{{ source(valuation.response.value?.source) }}</span>
        </div>
        <DataStatus :resource="valuation" />
        <template v-if="valuation.response.value">
          <div class="capital">
            总市值 <span>{{ v.currency }}</span>
            <strong>{{ compact(v.market_cap) }}</strong>
          </div>
          <dl class="pairs">
            <div v-for="[label, value] of multiples" :key="label">
              <dt>{{ label }}</dt>
              <dd>{{ value }}</dd>
            </div>
          </dl>
          <p v-if="v.as_of" class="meta">行情时间 {{ v.as_of.replace('T', ' ') }}</p>
        </template>
      </section>
    </div>
    <Financials :key="'fin-' + code" :code="code" :refresh="refresh" />
    <div class="bottom">
      <section id="stock-panel-profile" class="ui-card">
        <div class="row">
          <h3>公司档案</h3>
          <span class="meta">{{ source(company.response.value?.source) }}</span>
        </div>
        <DataStatus :resource="company" />
        <template v-if="profile.name">
          <h4>{{ profile.name }}</h4>
          <dl class="pairs">
            <div v-for="[label, value] of facts" :key="label">
              <dt>{{ label }}</dt>
              <dd>{{ value }}</dd>
            </div>
            <div v-if="profile.website">
              <dt>官方网站</dt>
              <dd>
                <a v-if="website" :href="website" target="_blank" rel="noopener noreferrer">{{
                  profile.website
                }}</a
                ><template v-else>{{ profile.website }}</template>
              </dd>
            </div>
          </dl>
          <details v-if="profile.description" open>
            <summary>公司简介</summary>
            <p>{{ profile.description }}</p>
          </details>
        </template>
      </section>
      <section id="stock-panel-dividends" class="ui-card">
        <div class="row">
          <div class="identity">
            <h3>现金分红</h3>
            <span class="meta">{{ source(dividends.response.value?.source) }}</span>
          </div>
          <select v-model="dividendSource" aria-label="分红来源">
            <option value="auto">自动选源</option>
            <option v-for="key in dividendOptions" :key="key" :value="key">{{ source(key) }}</option>
          </select>
        </div>
        <DataStatus :resource="dividends" />
        <template v-if="events.length">
          <p class="meta">
            每股派息 · {{ dividends.response.value.basis === 'reported' ? '披露口径' : '来源已按拆股调整' }} ·
            共 {{ events.length }} 次
          </p>
          <div class="scroll dividend-table">
            <table class="ui-data-table">
              <thead>
                <tr>
                  <th>除息日</th>
                  <th>每股金额</th>
                  <th>派息日</th>
                  <th>登记日</th>
                  <th>公告日</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, i) in events" :key="i">
                  <td>{{ item.ex_date }}</td>
                  <td>
                    <span
                      class="cash"
                      :style="{ '--share': (item.cash_per_share / maxCash[item.currency]) * 100 + '%' }"
                      >{{ item.cash_per_share }} {{ item.currency }}</span
                    >
                  </td>
                  <td>{{ item.payment_date || '—' }}</td>
                  <td>{{ item.record_date || '—' }}</td>
                  <td>{{ item.declaration_date || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted, onUnmounted } from 'vue'
import PriceChart from './PriceChart.vue'
import Financials from './Financials.vue'
import DataStatus from './DataStatus.vue'
import { useStockData, displayCode, mainland, fmt, price, compact, signed, pct, tone, source } from './api'
import './stocks.css'

const props = defineProps({ code: String })
const refresh = ref(0)
const context = reactive({ code: computed(() => props.code), refresh })
const quote = useStockData(context, 'quote')
const valuation = useStockData(context, 'valuation')
const company = useStockData(context, 'profile')
const dividendSource = ref('auto')
const dividendOptions = computed(() => {
  const code = props.code.toUpperCase()
  const extra = /^(?:SH|SZ|BJ)?[0-9]{6}(?:[.](?:SH|SS|SZ|BJ))?$/.test(code)
    ? ['sina', 'cninfo']
    : /^(?:HK)?[0-9]{4,5}(?:[.]HK)?$/.test(code)
      ? ['eastmoney', 'ths']
      : /^[A-Z]{1,6}(-[A-Z])?$/.test(code)
        ? ['nasdaq']
        : []
  return [...extra, 'yfinance']
})
const dividends = useStockData(context, 'dividends', () => ({ source: dividendSource.value }))
let timer
onMounted(() => {
  timer = setInterval(() => {
    if (!document.hidden && !quote.pending.value && quote.response.value) quote.retry()
  }, 60000)
})
onUnmounted(() => clearInterval(timer))
const q = computed(() => quote.response.value?.data || {})
const v = computed(() => valuation.response.value?.data || {})
const profile = computed(() => company.response.value?.data || {})
const exchange = computed(
  () =>
    profile.value.exchange ||
    { sh: '上交所', sz: '深交所', bj: '北交所', hk: '港交所', us: '美股' }[q.value.exchange] ||
    q.value.exchange ||
    '股票'
)
const kind = computed(() => ({ daily_bar: '日线收盘', delayed: '延迟行情' })[q.value.kind] || '最新行情')
const snapshot = computed(() => {
  const r = q.value
  return [
    ['今开', price(r.open)],
    ['最高', price(r.high)],
    [
      '成交量',
      r.volume == null ? '—' : compact(r.volume) + (mainland(quote.response.value.symbol) ? '手' : '股')
    ],
    ['换手率', pct(r.turnoverRate)],
    ['昨收', price(r.prevClose)],
    ['最低', price(r.low)],
    ['成交额', compact(r.amount)],
    ['振幅', pct(r.amplitude)]
  ]
})
const multiples = computed(() => {
  const r = v.value
  const list = [
    ['市盈率 TTM', fmt(r.pe_ttm)],
    ['预测市盈率', fmt(r.forward_pe)],
    ['市净率 PB', fmt(r.pb)],
    ['市销率 TTM', fmt(r.ps_ttm)],
    ['股息率', pct(r.dividend_yield_pct)],
    ['企业价值', compact(r.enterprise_value)],
    ['EV / EBITDA', fmt(r.ev_ebitda)]
  ]
  if (r.pe_reported != null) list.unshift(['市盈率（来源口径）', fmt(r.pe_reported)])
  return list
})
const facts = computed(() => {
  const r = profile.value
  return [
    ['交易所', exchange.value],
    ['行业', r.industry],
    ['板块', r.sector],
    ['所属国家或地区', r.country],
    ['注册地', r.domicile],
    ['成立日期', r.founded],
    ['上市日期', r.listed_on],
    ['员工人数', r.employees && fmt(r.employees, 0)],
    ['交易币种', r.currency || q.value.currency],
    ['财报币种', r.financial_currency || v.value.financial_currency]
  ].filter((pair) => pair[1])
})
const website = computed(() => {
  const url = profile.value.website || ''
  return /^https?:\/\//i.test(url) ? url : /^www\.[\w.-]+/i.test(url) ? 'https://' + url : ''
})
const events = computed(() => dividends.response.value?.data || [])
const maxCash = computed(() =>
  events.value.reduce((acc, r) => {
    acc[r.currency] = Math.max(acc[r.currency] || 0, r.cash_per_share)
    return acc
  }, {})
)
</script>
