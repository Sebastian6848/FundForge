<template>
  <div class="overview">
    <section class="ui-card indices">
      <header>
        <h2>全球行情</h2>
        <SegmentedControl v-model="region" :items="tabs" aria-label="指数区域" />
        <span class="summary"
          ><b class="up">↑ {{ rises }}</b> <b class="down">↓ {{ falls }}</b></span
        >
        <button class="ui-btn" :disabled="busy" @click="refresh">{{ busy ? '同步中' : '刷新行情' }}</button>
      </header>
      <p v-if="failed">部分行情未更新，已保留可用数据。</p>
      <div class="matrix" :class="{ focused: region }">
        <section v-for="group in visible" :key="group.key" :class="group.key">
          <h3>
            {{ group.name }} <small>{{ group.date }}</small>
          </h3>
          <div class="quotes">
            <button
              v-for="q in group.rows"
              :key="q.code"
              class="quote"
              :class="direction(q.pct)"
              :disabled="q.price == null"
              :title="label(q)"
              @click="selected = q.code"
            >
              <span>{{ q.code === 'KOSPI' ? '韩国 KOSPI' : q.name }} <small v-if="q.stale">缓存</small></span>
              <template v-if="q.price != null">
                <strong>{{ q.price.toFixed(2) }}</strong>
                <Sparkline v-if="q.points.length > 1" :points="q.points" />
                <span class="delta"
                  >{{ signed(q.change) }} <b>{{ signed(q.pct) }}%</b></span
                >
              </template>
              <small v-else>暂无报价</small>
            </button>
          </div>
          <p v-if="!group.rows.length">{{ busy ? '获取行情中…' : '暂不可用，请刷新行情' }}</p>
        </section>
      </div>
      <footer>交易所当地日期 · 行情可能延迟 · 点击指数查看分时和来源</footer>
    </section>
    <QuoteDialog v-if="active" :quote="active" :international="international" @close="selected = ''" />
    <MacroBoard />
    <SectorMap :international="international" />
    <LocalMarkets :international="international" />
  </div>
</template>
<script setup>
import { computed, ref } from 'vue'
import { marketAPI } from '../api'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'
import { useFeed, direction, signed } from './overview/feed'
import Sparkline from './overview/Sparkline.vue'
import QuoteDialog from './overview/QuoteDialog.vue'
import SectorMap from './overview/SectorMap.vue'
import MacroBoard from './overview/MacroBoard.vue'
import LocalMarkets from './overview/LocalMarkets.vue'
defineProps({ international: Boolean })
const region = ref('')
const selected = ref('')
const tabs = [
  { value: '', label: '全部' },
  { value: 'asia', label: '亚太' },
  { value: 'us', label: '美洲' },
  { value: 'europe', label: '欧洲' }
]
const feeds = tabs.slice(1).map(({ value, label }) => ({
  key: value,
  name: label,
  ...useFeed(() => marketAPI.world(value))
}))
function dateOf(q) {
  return q.as_of
    ? new Date(q.as_of).toLocaleDateString('zh-CN', { timeZone: q.zone, month: '2-digit', day: '2-digit' })
    : ''
}
function label(q) {
  return [q.code, dateOf(q), q.source, q.points.length < 2 ? '分时暂缺' : '查看分时'].join(' · ')
}
const visible = computed(() =>
  feeds
    .filter((f) => !region.value || f.key === region.value)
    .map((f) => {
      const rows = f.result.value?.data || []
      const date = [...new Set(rows.map(dateOf).filter(Boolean))].sort().join('、')
      return { key: f.key, name: f.name, rows, date }
    })
)
const all = computed(() => visible.value.flatMap((g) => g.rows))
const active = computed(() => all.value.find((q) => q.code === selected.value))
const rises = computed(() => all.value.filter((q) => q.pct > 0).length)
const falls = computed(() => all.value.filter((q) => q.pct < 0).length)
const busy = computed(() => feeds.some((f) => f.loading.value))
const failed = computed(() => feeds.some((f) => f.failed.value))
const refresh = () => feeds.forEach((f) => f.refresh())
</script>
<style scoped>
.overview {
  display: grid;
  gap: 14px;
  container-type: inline-size;
  grid-template-columns: minmax(0, 1fr);
}
.overview :deep(header) {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 16px;
}
.overview :deep(h2) {
  font-size: 15px;
  font-weight: 650;
  margin: 0;
}
.overview :deep(.up) {
  color: var(--up);
}
.overview :deep(.down) {
  color: var(--down);
}
.overview :deep(.flat) {
  color: var(--text-secondary);
}
.overview :deep(footer),
.overview :deep(p) {
  margin: 0;
  font-size: 11px;
  color: var(--text-secondary);
  padding: 9px 16px;
}
.summary {
  margin-left: auto;
  display: flex;
  gap: 10px;
  font-size: 12px;
}
.matrix {
  display: grid;
  grid-template-columns: 2fr 1fr 1fr;
}
.matrix.focused {
  grid-template-columns: 1fr;
}
h3 {
  margin: 0;
  background: var(--bg-subtle);
  font-size: 12px;
  font-weight: 600;
  padding: 6px 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
small {
  font-weight: 400;
  color: var(--text-secondary);
  font-size: 11px;
}
.quotes {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
}
.asia .quotes {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.focused .quotes {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.quote {
  display: grid;
  position: relative;
  padding: 9px 12px;
  gap: 2px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  font: 12px var(--font-num);
  border: 0;
  border-right: 1px solid var(--border-subtle);
  border-bottom: 1px solid var(--border-subtle);
}
.quote:hover,
.quote:focus-visible {
  background: var(--bg-active);
}
.quote:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
.quote > span:first-child {
  color: var(--text-secondary);
  font: 500 12px var(--font-sans);
}
.quote strong {
  font-weight: 650;
  font-size: 17px;
  color: var(--text-primary);
}
.delta {
  display: flex;
  gap: 8px;
}
.quote svg {
  width: 38%;
  position: absolute;
  right: 8px;
  top: 25%;
  height: 38%;
}
@container (max-width:735px) {
  .matrix {
    grid-template-columns: 1fr 1fr;
  }
  .asia {
    grid-column: 1/-1;
  }
  .asia .quotes,
  .focused .quotes {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .quotes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .quote svg {
    width: 30%;
  }
}
@container (max-width:610px) {
  .matrix {
    grid-template-columns: 1fr;
  }
  .asia .quotes,
  .focused .quotes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .summary {
    display: none;
  }
  .indices header {
    gap: 6px;
    padding: 10px;
  }
  .quote {
    padding: 9px;
  }
  .quote strong {
    font-size: 15px;
  }
  .quote svg {
    top: 31%;
    height: 29%;
  }
}
@container (max-width:350px) {
  .quote svg {
    width: 26%;
    right: 4px;
  }
  .quote {
    font-size: 11px;
  }
}
</style>
