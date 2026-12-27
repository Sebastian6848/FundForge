<template>
  <UiCard
    title="本基金综合诊断"
    :expandable="expandable"
    :expanded="isExpanded"
    @expand="$emit('expand')"
  >
    <template #actions>
      <span v-if="avgScore != null" class="avg-badge tabular-nums" :class="getScoreClass(avgScore)">
        综合 {{ avgScore }}
      </span>
    </template>

    <div v-if="hasEvalData" class="eval-layout">
      <div class="radar-pane">
        <div ref="radarChartEl" class="radar-chart"></div>
      </div>

      <div class="bars-pane">
        <div v-for="item in evalItems" :key="item.name" class="bar-row">
          <div class="bar-meta">
            <span class="bar-name">{{ item.name }}</span>
            <strong class="bar-score tabular-nums" :class="getScoreClass(item.score)">
              {{ item.score }}
            </strong>
          </div>
          <div class="bar-track">
            <div
              class="bar-fill"
              :style="{ width: Math.min(Math.max(Number(item.score) || 0, 0), 100) + '%', background: getBarColor(item.score) }"
            ></div>
          </div>
        </div>
      </div>
    </div>
    <div v-else class="empty-wrap">暂无评价数据</div>
  </UiCard>
</template>

<script>
import { ref, computed } from 'vue'
import UiCard from '../../../../shared/components/UiCard.vue'
import { baseTooltip, getChartPalette, useEChart } from '../../../../shared/chartTheme'

export default {
  name: 'FundAbilityEval',
  components: { UiCard },
  emits: ['expand'],
  props: {
    performanceEvaluation: { type: Object, default: () => ({}) },
    expandable: { type: Boolean, default: false },
    isExpanded: { type: Boolean, default: false }
  },
  setup(props) {
    const radarChartEl = ref(null)

    const hasEvalData = computed(() => {
      const data = props.performanceEvaluation?.data
      return Array.isArray(data) && data.some(v => v !== null)
    })

    const avgScore = computed(() => props.performanceEvaluation?.avr ?? null)

    const evalItems = computed(() => {
      const categories = props.performanceEvaluation?.categories || []
      const data = props.performanceEvaluation?.data || []
      return categories.map((name, index) => ({
        name,
        score: data[index] ?? 0
      }))
    })

    const getScoreClass = (score) => {
      if (score >= 70) return 'is-good'
      if (score >= 45) return 'is-mid'
      return 'is-low'
    }

    const getBarColor = (score) => {
      if (score >= 70) return 'var(--accent)'
      if (score >= 45) return 'var(--warning)'
      return 'var(--flat)'
    }

    const buildOption = (dark) => {
      if (!hasEvalData.value) return null
      const p = getChartPalette(dark)
      const categories = props.performanceEvaluation?.categories || []
      const data = props.performanceEvaluation?.data || []

      return {
        tooltip: baseTooltip(dark, { trigger: 'item' }),
        radar: {
          indicator: categories.map(name => ({ name, max: 100 })),
          radius: '52%',
          center: ['50%', '52%'],
          axisNameGap: 6,
          axisName: { color: p.textSecondary, fontSize: 11 },
          splitArea: { areaStyle: { color: p.radarSplit } },
          axisLine: { lineStyle: { color: p.axisLine } },
          splitLine: { lineStyle: { color: p.axisLine } }
        },
        series: [{
          type: 'radar',
          symbolSize: 4,
          data: [{
            value: data,
            name: '综合评分',
            areaStyle: { color: p.primaryArea },
            lineStyle: { color: p.primary, width: 1.8 },
            itemStyle: { color: p.primary }
          }]
        }]
      }
    }

    useEChart(radarChartEl, buildOption, [() => props.performanceEvaluation])

    return {
      radarChartEl,
      hasEvalData,
      avgScore,
      evalItems,
      getScoreClass,
      getBarColor
    }
  }
}
</script>

<style scoped>
.avg-badge {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--radius-sm);
  font-size: 11.5px;
  font-weight: 600;
  background: var(--bg-muted);
  color: var(--text-secondary);
}

.avg-badge.is-good {
  background: var(--accent-soft);
  color: var(--accent);
}

.avg-badge.is-mid {
  background: var(--warning-soft);
  color: var(--warning);
}

.eval-layout {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(210px, 1.2fr) minmax(136px, 1fr);
  gap: 14px;
  align-items: center;
}

.radar-pane {
  height: 100%;
  min-height: 210px;
}

.radar-chart {
  width: 100%;
  height: 100%;
  min-height: 210px;
}

.bars-pane {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.bar-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.bar-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
}

.bar-name {
  color: var(--text-secondary);
  white-space: nowrap;
}

.bar-score {
  font-weight: 600;
  color: var(--text-primary);
}

.bar-score.is-good { color: var(--accent); }
.bar-score.is-mid { color: var(--warning); }
.bar-score.is-low { color: var(--flat); }

.bar-track {
  height: 6px;
  border-radius: 3px;
  background: var(--bg-muted);
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.25s ease;
}

.empty-wrap {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-tertiary);
  font-size: 13px;
}

@media (max-width: 560px) {
  .eval-layout {
    grid-template-columns: 1fr;
  }
}
</style>
