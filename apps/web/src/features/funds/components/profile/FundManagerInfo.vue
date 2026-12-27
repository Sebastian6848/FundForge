<template>
  <UiCard
    title="基金经理能力评估"
    :meta="managers.length > 1 ? `共 ${managers.length} 位经理` : ''"
    :expandable="expandable"
    :expanded="isExpanded"
    @expand="$emit('expand')"
  >
    <div v-if="hasManagers" class="managers-list">
      <div
        v-for="(manager, index) in managers"
        :key="manager.id || index"
        class="manager-card"
      >
        <div class="manager-top">
          <div class="manager-title">
            <span class="manager-name">{{ manager.name || '未知' }}</span>
            <span v-if="manager.star_rating" class="star-rating" :aria-label="`${manager.star_rating}星`">
              <span v-for="i in 5" :key="i" class="star" :class="{ filled: i <= manager.star_rating }">★</span>
            </span>
          </div>
          <div class="manager-meta tabular-nums">
            <span v-if="manager.work_experience">从业 {{ manager.work_experience }}</span>
            <span v-if="manager.managed_fund_size">规模 {{ manager.managed_fund_size }}</span>
            <span v-if="manager.ability_assessment?.average_score" class="score-pill">
              综合 {{ manager.ability_assessment.average_score }}
            </span>
          </div>
        </div>

        <div class="manager-body" :class="{ 'has-both': hasAbilityData(manager) && hasPerformanceData(manager) }">
          <div v-if="hasAbilityData(manager)" class="radar-wrap">
            <div :ref="el => setChartRef(el, index)" class="radar-el"></div>
          </div>

          <div v-if="hasPerformanceData(manager)" class="perf-wrap">
            <div class="sub-label">任职业绩</div>
            <div class="perf-list">
              <div v-for="(item, idx) in getPerformanceItems(manager)" :key="idx" class="perf-row">
                <span class="perf-name">{{ item.name }}</span>
                <span class="perf-val tabular-nums" :class="getValueClass(item.value)">
                  {{ formatPercent(item.value) }}
                </span>
              </div>
            </div>
          </div>
          <div v-else-if="hasAbilityData(manager)" class="perf-wrap">
            <div class="sub-label">分项评分</div>
            <div class="perf-list">
              <div
                v-for="(cat, idx) in manager.ability_assessment.categories"
                :key="cat"
                class="score-row"
              >
                <div class="score-row-head">
                  <span>{{ cat }}</span>
                  <strong class="tabular-nums">{{ manager.ability_assessment.scores[idx] ?? '--' }}</strong>
                </div>
                <div class="score-track">
                  <div
                    class="score-fill"
                    :style="{ width: Math.min(Number(manager.ability_assessment.scores[idx] || 0), 100) + '%' }"
                  ></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
    <div v-else class="empty-wrap">暂无基金经理信息</div>
  </UiCard>
</template>

<script>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from '../../../../shared/charts'
import UiCard from '../../../../shared/components/UiCard.vue'
import { baseTooltip, getChartPalette, useIsDark } from '../../../../shared/chartTheme'

export default {
  name: 'FundManagerInfo',
  components: { UiCard },
  emits: ['expand'],
  props: {
    fundManagers: { type: Array, default: () => [] },
    expandable: { type: Boolean, default: false },
    isExpanded: { type: Boolean, default: false }
  },
  setup(props) {
    const isDark = useIsDark()
    const chartRefs = ref({})
    const chartInstances = {}
    const observers = {}

    const managers = computed(() => props.fundManagers || [])
    const hasManagers = computed(() => managers.value.length > 0)

    const setChartRef = (el, index) => {
      if (el) chartRefs.value[index] = el
      else delete chartRefs.value[index]
    }

    const hasAbilityData = (manager) => {
      const ability = manager?.ability_assessment
      return Boolean(ability && ability.categories?.length > 0 && ability.scores?.length > 0)
    }

    const hasPerformanceData = (manager) => {
      const perf = manager?.performance
      return Boolean(perf && perf.categories?.length > 0 && perf.series?.[0]?.data?.length > 0)
    }

    const getPerformanceItems = (manager) => {
      const perf = manager?.performance
      if (!perf || !perf.categories?.length || !perf.series?.[0]?.data?.length) return []
      const dataArr = perf.series[0].data
      return perf.categories.map((cat, idx) => {
        const item = dataArr[idx]
        const value = typeof item === 'object' ? (item?.y ?? item?.value ?? null) : item
        return { name: cat, value }
      })
    }

    const getValueClass = (val) => {
      if (val === null || val === undefined || val === '--') return ''
      const num = parseFloat(val)
      return num > 0 ? 'ui-text-up' : num < 0 ? 'ui-text-down' : ''
    }

    const formatPercent = (val) => {
      if (val === null || val === undefined || val === '--') return '--'
      const num = parseFloat(val)
      if (isNaN(num)) return '--'
      return (num > 0 ? '+' : '') + num.toFixed(2) + '%'
    }

    const renderRadar = (index) => {
      const el = chartRefs.value[index]
      const manager = managers.value[index]
      if (!el || !hasAbilityData(manager) || el.clientWidth === 0 || el.clientHeight === 0) return

      const p = getChartPalette(isDark.value)
      const ability = manager.ability_assessment
      if (!chartInstances[index] || chartInstances[index].getDom() !== el) {
        chartInstances[index]?.dispose()
        chartInstances[index] = echarts.init(el)
      }

      chartInstances[index].setOption({
        backgroundColor: 'transparent',
        tooltip: baseTooltip(isDark.value, { trigger: 'item' }),
        radar: {
          indicator: ability.categories.map(cat => ({ name: cat, max: 100 })),
          shape: 'polygon',
          splitNumber: 4,
          radius: '52%',
          center: ['50%', '52%'],
          axisNameGap: 6,
          axisName: { color: p.textSecondary, fontSize: 11 },
          splitLine: { lineStyle: { color: p.axisLine } },
          axisLine: { lineStyle: { color: p.axisLine } },
          splitArea: { areaStyle: { color: p.radarSplit } }
        },
        series: [{
          type: 'radar',
          symbolSize: 4,
          data: [{
            value: ability.scores,
            name: manager.name || '能力评估',
            areaStyle: { color: p.primaryArea },
            lineStyle: { color: p.primary, width: 1.8 },
            itemStyle: { color: p.primary }
          }]
        }]
      }, true)
      chartInstances[index].resize()

      if (!observers[index] && typeof ResizeObserver !== 'undefined') {
        observers[index] = new ResizeObserver(() => {
          if (el.clientWidth > 0 && el.clientHeight > 0) chartInstances[index]?.resize()
        })
        observers[index].observe(el)
      }
    }

    const renderAll = () => {
      nextTick(() => managers.value.forEach((_, idx) => renderRadar(idx)))
    }

    const disposeAll = () => {
      Object.values(observers).forEach(ro => ro.disconnect())
      Object.values(chartInstances).forEach(inst => inst.dispose())
    }

    onMounted(renderAll)
    watch([() => props.fundManagers, isDark], renderAll, { deep: true })
    onUnmounted(disposeAll)

    return {
      managers,
      hasManagers,
      setChartRef,
      hasAbilityData,
      hasPerformanceData,
      getPerformanceItems,
      getValueClass,
      formatPercent
    }
  }
}
</script>

<style scoped>
.managers-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.manager-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex-shrink: 0;
  min-height: 235px;
}

.manager-card + .manager-card {
  padding-top: 12px;
  border-top: 1px solid var(--border-subtle);
}

.manager-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.manager-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.manager-name {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--text-primary);
}

.star-rating {
  font-size: 11px;
  letter-spacing: 1px;
}

.star {
  color: var(--border-strong);
}

.star.filled {
  color: var(--warning);
}

.manager-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: var(--text-secondary);
  flex-wrap: wrap;
}

.score-pill {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
  font-size: 11.5px;
}

.manager-body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  align-items: center;
}

.manager-body.has-both,
.manager-body:has(.radar-wrap):has(.perf-wrap) {
  grid-template-columns: minmax(180px, 1.05fr) minmax(0, 1fr);
}

.radar-wrap {
  height: 100%;
  min-height: 185px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.radar-el {
  width: 100%;
  height: 100%;
  min-height: 185px;
}

.perf-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.sub-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-tertiary);
}

.perf-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.perf-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  border-radius: var(--radius-md);
  background: var(--bg-subtle);
  font-size: 12.5px;
}

.perf-name {
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.perf-val {
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
}

.score-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.score-row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-secondary);
}

.score-row-head strong {
  color: var(--text-primary);
  font-weight: 600;
}

.score-track {
  height: 5px;
  border-radius: 3px;
  background: var(--bg-muted);
  overflow: hidden;
}

.score-fill {
  height: 100%;
  border-radius: 3px;
  background: var(--accent);
}

.empty-wrap {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-tertiary);
  font-size: 13px;
}

@media (max-width: 640px) {
  .manager-body.has-both,
  .manager-body:has(.radar-wrap):has(.perf-wrap) {
    grid-template-columns: 1fr;
  }
}
</style>
