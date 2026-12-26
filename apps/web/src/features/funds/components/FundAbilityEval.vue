<template>
  <div class="ability-card">
    <div class="card-header">
      <h3>本基金历史表现</h3>
      <div class="avg-score" v-if="avgScore">
        <span class="score-label">综合</span>
        <span class="score-value" :class="getScoreClass(avgScore)">{{ avgScore }}</span>
      </div>
    </div>
    <div class="card-body">
      <div v-if="hasEvalData" class="eval-content">
        <div ref="radarChartEl" class="radar-chart"></div>
        <div class="eval-details">
          <div 
            v-for="(item, index) in evalItems" 
            :key="index" 
            class="eval-item"
          >
            <div class="eval-item-header">
              <span class="eval-name">{{ item.name }}</span>
              <span class="eval-score" :class="getScoreClass(item.score)">{{ item.score }}</span>
            </div>
            <div class="eval-bar">
              <div class="eval-bar-fill" :style="{ width: item.score + '%', background: getBarColor(item.score) }"></div>
            </div>
          </div>
        </div>
      </div>
      <div v-else class="no-data">
        <p>暂无评价数据</p>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import * as echarts from '../../../shared/charts'

export default {
  name: 'FundAbilityEval',
  props: {
    performanceEvaluation: {
      type: Object,
      default: () => ({})
    }
  },
  setup(props) {
    const radarChartEl = ref(null)
    let radarChart = null

    const hasEvalData = computed(() => {
      const data = props.performanceEvaluation?.data
      return data && Array.isArray(data) && data.some(v => v !== null)
    })

    const avgScore = computed(() => props.performanceEvaluation?.avr || null)

    const evalItems = computed(() => {
      const categories = props.performanceEvaluation?.categories || []
      const data = props.performanceEvaluation?.data || []
      
      return categories.map((name, index) => ({
        name,
        score: data[index] ?? 0
      }))
    })

    const getScoreClass = (score) => {
      if (score >= 80) return 'excellent'
      if (score >= 60) return 'good'
      if (score >= 40) return 'normal'
      return 'poor'
    }

    const getBarColor = (score) => {
      if (score >= 80) return 'linear-gradient(90deg, rgba(107, 127, 215, 0.92) 0%, rgba(147, 137, 201, 0.72) 100%)'
      if (score >= 60) return 'linear-gradient(90deg, rgba(107, 127, 215, 0.75) 0%, rgba(173, 184, 232, 0.58) 100%)'
      if (score >= 40) return 'linear-gradient(90deg, rgba(198, 146, 83, 0.75) 0%, rgba(224, 186, 133, 0.55) 100%)'
      return 'linear-gradient(90deg, rgba(200, 107, 115, 0.75) 0%, rgba(224, 156, 162, 0.55) 100%)'
    }

    const initRadarChart = () => {
      if (!radarChartEl.value || !hasEvalData.value) return

      if (radarChart) radarChart.dispose()
      radarChart = echarts.init(radarChartEl.value)

      const categories = props.performanceEvaluation?.categories || []
      const data = props.performanceEvaluation?.data || []

      const option = {
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'item',
          confine: true,
          backgroundColor: 'rgba(255, 255, 255, 0.94)',
          borderColor: 'rgba(130, 146, 174, 0.22)',
          borderWidth: 1,
          textStyle: { color: '#243041', fontSize: 12 },
          extraCssText: 'backdrop-filter: blur(12px); border-radius: 12px; box-shadow: 0 10px 28px rgba(36,48,65,0.12);'
        },
        radar: {
          indicator: categories.map(name => ({
            name,
            max: 100
          })),
          radius: '58%',
          axisName: {
            color: '#58697f',
            fontSize: 11,
            fontWeight: 500
          },
          axisNameGap: 10,
          splitArea: {
            areaStyle: {
              color: ['rgba(107, 127, 215, 0.03)', 'rgba(107, 127, 215, 0.07)']
            }
          },
          axisLine: {
            lineStyle: {
              color: 'rgba(130, 146, 174, 0.22)'
            }
          },
          splitLine: {
            lineStyle: {
              color: 'rgba(130, 146, 174, 0.20)'
            }
          }
        },
        series: [{
          type: 'radar',
          data: [{
            value: data,
            name: '能力评分',
            areaStyle: {
              color: 'rgba(107, 127, 215, 0.20)'
            },
            lineStyle: {
              color: '#6b7fd7',
              width: 2
            },
            itemStyle: {
              color: '#6b7fd7',
              borderColor: '#ffffff',
              borderWidth: 1.5
            }
          }]
        }]
      }

      radarChart.setOption(option)
    }

    onMounted(() => {
      nextTick(() => {
        initRadarChart()
      })
    })

    watch(() => props.performanceEvaluation, () => {
      nextTick(() => {
        initRadarChart()
      })
    }, { deep: true })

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
.ability-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.card-header {
  background: transparent;
  border-bottom: 1px solid var(--glass-border-subtle);
  padding: 13px 16px;
  flex-shrink: 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-header h3 { margin: 0; color: var(--text-primary); font-size: 14.5px; font-weight: 700; }
.avg-score { display: flex; align-items: center; gap: 6px; }
.score-label { font-size: 11px; color: var(--text-tertiary); }

.score-value {
  font-size: 14px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: var(--radius-pill);
  background: var(--glass-bg-subtle);
  font-variant-numeric: tabular-nums;
}

.score-value.excellent,
.score-value.good { color: var(--accent-primary); background: var(--accent-primary-soft); }
.eval-score.excellent,
.eval-score.good { color: var(--accent-primary); }
.score-value.normal { color: var(--warning-color); background: var(--warning-bg); }
.score-value.poor { color: var(--up-color); background: var(--up-bg); }

.card-body { padding: 12px; flex: 1; overflow-y: auto; }
.eval-content { display: flex; flex-direction: column; height: 100%; }
.radar-chart { width: 100%; height: 180px; flex-shrink: 0; }
.eval-details { display: flex; flex-direction: column; gap: 8px; flex: 1; }

.eval-item {
  padding: 7px 10px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-sm);
}

.eval-item-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px; }
.eval-name { font-size: 12px; font-weight: 600; color: var(--text-secondary); }
.eval-score { font-size: 12.5px; font-weight: 700; font-variant-numeric: tabular-nums; color: var(--text-primary); }
.eval-score.normal { color: var(--warning-color); }
.eval-score.poor { color: var(--up-color); }

.eval-bar { height: 5px; background: var(--glass-border-subtle); border-radius: var(--radius-pill); overflow: hidden; }
.eval-bar-fill { height: 100%; border-radius: var(--radius-pill); transition: width 0.3s ease; }
.no-data { display: flex; align-items: center; justify-content: center; height: 100%; color: var(--text-tertiary); font-size: 13px; }
</style>
