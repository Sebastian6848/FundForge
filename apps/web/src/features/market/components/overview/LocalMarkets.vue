<template>
  <TrendPanel />
  <TrendPanel commodities :international="international" />
  <section class="ui-card local">
    <header><h2>现货贵金属</h2></header>
    <div v-if="quotes.length" class="metals">
      <div v-for="item in quotes" :key="item.name" :title="item.update_time">
        <span
          >{{ item.name }} <small>{{ item.unit }}</small></span
        >
        <span class="price">
          <strong>{{ item.price }}</strong>
          <b :class="direction(item.change)">{{ item.change > 0 ? '+' : '' }}{{ item.change_pct ?? '—' }}</b>
        </span>
      </div>
    </div>
    <p v-else>{{ loading ? '同步中…' : '暂无有效报价' }}</p>
    <footer v-if="failed">
      部分数据更新失败
      <button class="ui-btn" @click="refresh">重试</button>
    </footer>
  </section>
</template>
<script setup>
import { computed } from 'vue'
import TrendPanel from './TrendPanel.vue'
import { marketAPI } from '../../api'
import { useFeed, direction } from './feed'

defineProps({ international: Boolean })
const { result, loading, failed, refresh } = useFeed(marketAPI.metals)
const quotes = computed(() => result.value?.data || [])
</script>
<style scoped>
.metals {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px 8px;
  padding: 0 16px 16px;
  font-size: 12px;
}
.metals div {
  display: grid;
  gap: 5px;
  align-items: baseline;
  grid-template-rows: auto 1fr;
}
.price {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: baseline;
}
strong {
  font-size: 17px;
}
small {
  font-size: 11px;
  color: var(--text-secondary);
}
@container (max-width: 650px) {
  .metals {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@container (max-width: 455px) {
  .metals {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
