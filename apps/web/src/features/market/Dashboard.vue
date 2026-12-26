<template>
  <!-- 基金对比视图（全宽舒展） -->
  <FundComparison
    v-if="compareMode && compareFunds.length >= 2"
    :compareFunds="compareFunds"
    @remove-fund="handleRemoveFromCompare"
    @clear-funds="handleClearCompare"
  />
  <!-- 市场大盘主页（舒展主区 + 右侧 Glisse 分段胶囊栏） -->
  <div v-else class="market-home-layout">
    <div class="market-home-main">
      <MarketOverview
        :showGoldHistory="true"
        :showSSE30Min="true"
      />
    </div>

    <aside class="market-home-rail">
      <SegmentedControl
        v-model="railTab"
        :items="railTabs"
        aria-label="侧栏切换"
        size="md"
        block
      />

      <div class="rail-panel-body">
        <FundWatchlist
          v-show="railTab === 'watchlist'"
          @view-fund="handleDashboardFundView"
          @add-to-compare="handleAddToCompare"
          :compareMode="compareMode"
          :compareFunds="compareFunds"
          :showCompareToggle="true"
          @toggle-compare="toggleCompareMode"
        />
        <FlashNews
          v-show="railTab === 'news'"
          :count="30"
          :refreshInterval="30000"
        />
        <SectorRank
          v-show="railTab === 'sector'"
          :limit="90"
        />
      </div>
    </aside>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useWorkspace } from '../../app/workspace'
import SegmentedControl from '../../shared/components/SegmentedControl.vue'
import FundComparison from '../comparison/components/FundComparison.vue'
import MarketOverview from './components/MarketOverview.vue'
import FundWatchlist from '../watchlist/components/FundWatchlist.vue'
import FlashNews from './components/FlashNews.vue'
import SectorRank from './components/SectorRank.vue'

const store = useWorkspace()
const { compareFunds } = storeToRefs(store)
const { handleRemoveFromCompare, handleClearCompare, handleAddToCompare, toggleCompareMode } = store
const handleDashboardFundView = store.openFund
const route = useRoute()
const compareMode = computed(() => route.name === 'compare')
const railTab = ref('watchlist')
const railTabs = [
  { value: 'watchlist', label: '自选' },
  { value: 'news', label: '快讯' },
  { value: 'sector', label: '板块' }
]
</script>
