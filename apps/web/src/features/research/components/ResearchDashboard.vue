<script setup>
import { ref } from 'vue'
import { useResearchBoard } from '../useResearchBoard'
import SeriesPanel from './series/SeriesPanel.vue'
import MarketPulse from './pulse/MarketPulse.vue'
import GroupAnalysis from './GroupAnalysis.vue'
import RankingOverlap from './RankingOverlap.vue'
import EtfTracking from './EtfTracking.vue'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'

defineEmits(['view-fund'])
const tabs = [
  { value: 'pulse', label: '市场情绪' },
  { value: 'series', label: '基准与宏观' },
  { value: 'fund-dashboard', label: '基金排行' },
  { value: 'industry-performance', label: '指数与 ETF' }
]
const active = ref('pulse')
const category = ref('gp')
const { board, loading, error, cachedAt, refresh } = useResearchBoard(() => active.value === 'series' ? null : [active.value])
</script>

<template>
  <section class="research">
    <div class="toolbar ui-card">
      <SegmentedControl v-model="active" :items="tabs" size="sm" aria-label="投研看板标签" />
      <span v-if="board" class="stamp" role="status">
        {{ error ? '更新失败，显示缓存' : active === 'pulse' ? '东方财富 · 北京时间' : '分组获取于' }}
        {{ active === 'pulse' ? board.captured_at.slice(0, 19).replace('T', ' ') : cachedAt }}
      </span>
      <button class="ui-btn" :disabled="loading" @click="refresh++">{{ loading ? '获取中…' : error ? '重试' : '刷新' }}</button>
    </div>
    <SeriesPanel v-if="active === 'series'" :refresh="refresh" />
    <p v-else-if="!board" role="status" class="ui-card status">{{ error || '正在获取' + tabs.find(tab => tab.value === active).label + '数据…' }}</p>
    <MarketPulse v-else-if="active === 'pulse'" :board="board" />
    <GroupAnalysis v-else :board="board" :themes="active === 'industry-performance'" v-model:category="category"
      @view-fund="$emit('view-fund', $event)" />
    <RankingOverlap v-if="active === 'fund-dashboard'" v-model:category="category" :revision="refresh" @view-fund="$emit('view-fund', $event)" />
    <EtfTracking v-if="active === 'industry-performance'" :revision="refresh" @view-fund="$emit('view-fund', $event)" />
  </section>
</template>

<style scoped>
.research { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; container-type: inline-size; }
.toolbar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 10px 14px; }
.stamp { color: var(--text-secondary); font-size: 12px; }
.toolbar > :first-child { margin-right: auto; max-width: 100%; overflow-x: auto; }
.status { text-align: center; padding: 32px 0; }
@media (max-width: 650px) {
  .toolbar { padding: 10px; gap: 6px; }
  .stamp { order: 3; width: 100%; }
}
</style>
