<template>
  <div class="market-board" :class="{ international }">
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
import { ref, watch } from 'vue'
import GlobalNews from './components/overview/GlobalNews.vue'
import MarketClock from './components/overview/MarketClock.vue'
import MarketOverview from './components/MarketOverview.vue'

const international = ref(localStorage.getItem('market-green-up') === 'true')
watch(international, (enabled) => localStorage.setItem('market-green-up', String(enabled)))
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
