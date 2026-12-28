<template>
  <!-- 基金对比视图（全宽舒展） -->
  <FundComparison
    v-if="compareMode && compareFunds.length >= 2"
    :compareFunds="compareFunds"
    @remove-fund="handleRemoveFromCompare"
    @clear-funds="handleClearCompare"
  />
  <section v-else-if="compareMode" class="ui-card compare-prompt">
    <p>已选 {{ compareFunds.length }} 只基金，至少选择 2 只基金进行对比。</p>
    <button class="ui-btn ui-btn-primary" @click="store.watchlistDrawerOpen = true">从自选中添加</button>
  </section>
  <div v-else class="market-board" :class="{ international }">
    <MarketClock v-model="international" />
    <div class="market-home-layout">
      <div class="market-home-main">
        <MarketOverview :international="international" />
      </div>

      <aside class="market-home-rail">
        <GlobalNews />
      </aside>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useWorkspace } from '../../app/workspace'
import FundComparison from '../comparison/components/FundComparison.vue'
import GlobalNews from './components/overview/GlobalNews.vue'
import MarketClock from './components/overview/MarketClock.vue'
import MarketOverview from './components/MarketOverview.vue'

const store = useWorkspace()
const { compareFunds } = storeToRefs(store)
const { handleRemoveFromCompare, handleClearCompare } = store
const route = useRoute()
const compareMode = computed(() => route.name === 'compare')
const international = ref(localStorage.getItem('market-green-up') === 'true')
watch(international, (enabled) => localStorage.setItem('market-green-up', String(enabled)))
</script>

<style scoped>
.compare-prompt {
  padding: 40px 16px;
  text-align: center;
  color: var(--text-secondary);
}
.compare-prompt p { margin: 0 0 16px; }
.market-board {
  font-variant-numeric: tabular-nums;
  --up-color: var(--up);
  --down-color: var(--down);
  --up-bg: var(--up-soft);
  --down-bg: var(--down-soft);
}
.market-board.international {
  --up: #009668;
  --down: #e53935;
  --up-soft: rgba(0, 168, 112, 0.09);
  --down-soft: rgba(229, 57, 53, 0.09);
}
:global(html[data-theme='dark'] .market-board.international) {
  --up: #34d399;
  --down: #f87171;
}
@media (min-width: 1100px) and (max-width: 1280px) {
  .market-home-layout {
    grid-template-columns: minmax(0, 1fr) 308px;
  }
  .market-home-rail {
    position: sticky;
    height: calc(100vh - 96px);
  }
}
</style>
