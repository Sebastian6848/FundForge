<script setup>
import { computed, ref, watch } from 'vue'
import { useResearchBoard } from '../useResearchBoard'

const props = defineProps({ revision: Number })
defineEmits(['view-fund'])
const { board, loading, error, cachedAt, refresh } = useResearchBoard(() => ['etf-tracking'])
watch(() => props.revision, () => refresh.value++)
const query = ref('')
const sort = ref('amount')
const rows = computed(() => board.value?.items.filter(r => (r.fund_name + r.fund_code).includes(query.value))
  .sort((a, b) => (b[sort.value] ?? -Infinity) - (a[sort.value] ?? -Infinity)))
const summary = computed(() => board.value?.summary)
const hasTurnover = computed(() => board.value?.items.some(row => row.turnover_rate != null))
const hasDiscount = computed(() => board.value?.items.some(row => row.discount_rate != null))
const amount = n => n == null ? '—' : (n / 1e8).toFixed(2) + ' 亿'
const percent = n => n == null ? '—' : n.toFixed(2) + '%'
</script>

<template>
  <section class="study panel ui-card">
    <header>
      <div>
        <h3>ETF 成交排行</h3>
        <p v-if="summary">{{ summary.source === 'akshare.sina' ? '新浪财经' : '东方财富' }} · {{ summary.total }} 只样本 · 展示成交前 {{ board.items.length }} 只 · 获取于 {{ cachedAt }}</p>
      </div>
      <div v-if="summary" class="breadth">
        <span class="up">上涨 {{ summary.positive }}</span> <span>持平 {{ summary.flat }}</span>
        <span class="down">下跌 {{ summary.negative }}</span> <b>总成交 {{ amount(summary.total_amount) }}</b>
      </div>
      <div class="controls">
        <input class="ui-btn" v-model.trim="query" type="search" aria-label="筛选 ETF" placeholder="名称 / 代码" />
        <select class="ui-btn" v-model="sort" aria-label="ETF 排序"><option value="amount">成交额</option><option value="change_percent">涨跌幅</option></select>
      </div>
    </header>
    <p v-if="error || loading" role="status">{{ error || '正在获取 ETF 数据…' }} <button v-if="error" class="ui-btn" @click="refresh++">重试</button></p>
    <template v-if="summary">
      <div class="distribution">
        <i v-for="(color, key) in { positive: 'var(--up)', flat: 'var(--text-tertiary)', negative: 'var(--down)' }" :key="key" :style="{ background: color, flex: summary[key] }"></i>
      </div>
      <p v-if="!rows.length">没有匹配的 ETF</p>
      <div v-else class="scroll">
        <table>
          <thead><tr>
            <th>基金名称 / 代码</th><th>最新价</th><th>涨跌幅</th><th>成交额</th><th>占样本成交</th>
            <th v-if="hasTurnover">换手率</th><th v-if="hasDiscount">折溢价率</th>
          </tr></thead>
          <tbody>
            <tr v-for="row in rows" :key="row.fund_code" @click="$emit('view-fund', row.fund_code)">
              <th><button :title="row.fund_name">{{ row.fund_name }}</button><small>{{ row.fund_code }}</small></th>
              <td>{{ row.latest_price.toFixed(3) }}</td>
              <td :class="{ up: row.change_percent > 0, down: row.change_percent < 0 }">{{ percent(row.change_percent) }}</td>
              <td class="amount"><i :style="{ width: (row.amount / board.items[0].amount || 0) * 100 + '%' }"></i>{{ amount(row.amount) }}</td>
              <td>{{ summary.total_amount && row.amount != null ? percent(100 * row.amount / summary.total_amount) : '—' }}</td>
              <td v-if="hasTurnover">{{ percent(row.turnover_rate) }}</td>
              <td v-if="hasDiscount">{{ percent(row.discount_rate) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>

<style scoped src="./study.css"></style>
<style scoped>
.breadth, .controls { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
input { width: 135px; cursor: text; }
.distribution { display: flex; height: 5px; gap: 2px; margin-bottom: 12px; border-radius: 3px; overflow: hidden; }
.amount { width: 25%; position: relative; }
.amount i { position: absolute; right: 0; top: 25%; height: 50%; background: var(--accent); opacity: .12; border-radius: 3px; }
.scroll { max-height: 540px; }
</style>
