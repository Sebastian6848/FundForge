<template>
  <!-- 基金对比视图（全宽舒展） -->
  <FundComparison
    v-if="compareMode && compareFunds.length >= 2"
    :compareFunds="compareFunds"
    @remove-fund="handleRemoveFromCompare"
    @clear-funds="handleClearCompare"
  />
  <!-- 市场大盘主页（舒展主区 + 右侧 Glisse 分段胶囊栏） -->
  <div v-else class="market-board" :class="{ international }">
    <MarketClock v-model="international" />
    <div class="market-home-layout">
      <div class="market-home-main">
        <MarketOverview :international="international" />
      </div>

      <aside class="market-home-rail">
        <SegmentedControl v-model="railTab" :items="railTabs" aria-label="侧栏切换" size="md" block />

        <div class="rail-panel-body">
          <GlobalNews v-show="railTab === 'global'" />
          <FundWatchlist
            v-show="railTab === 'watchlist'"
            @view-fund="handleDashboardFundView"
            @add-to-compare="handleAddToCompare"
            :compareMode="compareMode"
            :compareFunds="compareFunds"
            :showCompareToggle="true"
            @toggle-compare="toggleCompareMode"
          />
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useWorkspace } from '../../app/workspace'
import SegmentedControl from '../../shared/components/SegmentedControl.vue'
import FundComparison from '../comparison/components/FundComparison.vue'
import GlobalNews from './components/overview/GlobalNews.vue'
import MarketClock from './components/overview/MarketClock.vue'
import MarketOverview from './components/MarketOverview.vue'
import FundWatchlist from '../watchlist/components/FundWatchlist.vue'

const store = useWorkspace()
const { compareFunds } = storeToRefs(store)
const { handleRemoveFromCompare, handleClearCompare, handleAddToCompare, toggleCompareMode } = store
const handleDashboardFundView = store.openFund
const route = useRoute()
const compareMode = computed(() => route.name === 'compare')
const international = ref(localStorage.getItem('market-green-up') === 'true')
watch(international, (enabled) => localStorage.setItem('market-green-up', String(enabled)))
const railTab = ref(compareMode.value ? 'watchlist' : 'global')
watch(compareMode, (enabled) => {
  if (enabled) railTab.value = 'watchlist'
})
const railTabs = [
  { value: 'global', label: '全球新闻' },
  { value: 'watchlist', label: '自选' }
]
</script>

<style scoped>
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
