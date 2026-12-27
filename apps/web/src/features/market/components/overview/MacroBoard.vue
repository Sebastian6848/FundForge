<template>
  <section class="ui-card">
    <header>
      <h2>宏观与情绪</h2>
      <button class="ui-btn" @click="expanded = !expanded">{{ expanded ? '收起' : '更多资产' }}</button>
      <button v-if="failed || result?.missing.length" class="ui-btn" @click="refresh">重试缺失数据</button>
    </header>
    <div class="macro">
      <div v-for="q in rows" :key="q.code" :title="details(q)">
        <span>{{ q.name }} {{ q.stale ? '· 缓存' : '' }}</span>
        <strong>{{ q.price?.toFixed(digits[q.code] ?? 2) ?? '—' }}{{ units[q.code] }}</strong>
        <b v-if="q.code === 'CNN' && q.rating">{{ ratings[q.rating.toLowerCase()] || q.rating }}</b>
        <b v-else-if="q.pct != null" :class="direction(q.pct)">{{ signed(q.pct) }}%</b>
        <small v-if="expanded">{{ details(q) }}</small>
      </div>
    </div>
    <p v-if="!rows.length">{{ loading ? '读取宏观指标…' : '暂时无法更新' }}</p>
    <footer v-if="expanded">
      金银按美元/盎司，原油为近月期货美元/桶，加密货币按美元计价。美债显示收益率及相对涨跌幅。CNN 评分范围
      0–100。
    </footer>
  </section>
</template>
<script setup>
import { computed, ref } from 'vue'
import { marketAPI } from '../../api'
import { useFeed, signed, direction } from './feed'
const { result, loading, failed, refresh } = useFeed(() => marketAPI.world('macro'))
const expanded = ref(false)
const rows = computed(() => (result.value?.data || []).slice(0, expanded.value ? 20 : 8))
const digits = { CNN: 0, US10Y: 3, CNH: 4, EUR: 4, DXY: 3 }
const units = { US10Y: '%', CNN: ' / 100' }
const ratings = {
  'extreme greed': '极度贪婪',
  greed: '贪婪',
  neutral: '中性',
  fear: '恐惧',
  'extreme fear': '极度恐惧'
}
function details(q) {
  return q.source
    ? q.source +
        ' · ' +
        (q.as_of
          ? new Date(q.as_of).toLocaleString('zh-CN') +
            (q.interval === '1d' ? ' 日线起点' : q.interval ? ' 分时起点' : '')
          : '时间未知')
    : '暂缺'
}
</script>
<style scoped>
header button:first-of-type {
  margin-left: auto;
}
.macro {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.macro div {
  border-top: 1px solid var(--border-subtle);
  padding: 10px 13px;
  font-size: 12px;
  color: var(--text-secondary);
}
span,
small {
  display: block;
}
strong {
  font: 650 15px var(--font-num);
  color: var(--text-primary);
}
b {
  margin-left: 6px;
  font-size: 11px;
}
@container (max-width:680px) {
  .macro {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
