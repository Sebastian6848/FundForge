<template>
  <div class="backtest-layout">
    <aside class="backtest-side">
      <FundWatchlist
        @view-fund="handleFundSelected"
        @add-to-compare="handleAddToCompare"
        :compareMode="false"
        :compareFunds="compareFunds"
        :showCompareToggle="true"
        @toggle-compare="toggleCompareMode"
      />
    </aside>
    <div class="backtest-main">
      <FundBacktest :fundCode="selectedFundCode" />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useWorkspace, fundCode } from '../../app/workspace'
import FundWatchlist from '../watchlist/components/FundWatchlist.vue'
import FundBacktest from './components/FundBacktest.vue'

const route = useRoute()
const router = useRouter()
const store = useWorkspace()
const { compareFunds } = storeToRefs(store)
const { handleAddToCompare, toggleCompareMode } = store
const selectedFundCode = computed(() => String(route.params.code || ''))
const handleFundSelected = value => router.push({ name: 'backtest', params: { code: fundCode(value) } })
</script>
