<template>
  <div class="holder-structure-card">
    <div class="card-header">
      <h3>持有人结构</h3>
    </div>
    <div class="card-body">
      <div v-if="hasData" class="holder-content">
        <div class="chart-container">
          <div ref="chartEl" class="holder-chart"></div>
        </div>
        <div class="holder-table">
          <table>
            <thead>
              <tr>
                <th>时间</th>
                <th v-for="serie in series" :key="serie.name">
                  <span class="legend-dot" :style="{ background: getColor(serie.name) }"></span>
                  {{ formatLegendName(serie.name) }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(date, dateIndex) in categories" :key="dateIndex">
                <td class="date-cell">{{ date }}</td>
                <td v-for="serie in series" :key="serie.name" class="value-cell">
                  {{ formatValue(serie.data[dateIndex]) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div v-else class="no-data">
        <p>暂无持有人结构数据</p>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import * as echarts from '../../../shared/charts'

export default {
  name: 'FundHolderStructure',
  props: {
    holderStructure: {
      type: Object,
      default: () => ({})
    }
  },
  setup(props) {
    const chartEl = ref(null)
    let chartInstance = null

    const categories = computed(() => props.holderStructure?.categories || [])
    const series = computed(() => props.holderStructure?.series || [])
    const hasData = computed(() => categories.value.length > 0 && series.value.length > 0)

    const colors = {
      '机构持有比例': '#6b7fd7', // 雾霾蓝紫
      '个人持有比例': '#c86b73', // 柔雾玫瑰红
      '内部持有比例': '#4f9a83', // 柔雾鼠尾草绿
      '机构持有': '#6b7fd7',
      '个人持有': '#c86b73',
      '内部持有': '#4f9a83'
    }

    const getColor = (name) => {
      return colors[name] || '#6b7fd7'
    }

    const formatLegendName = (name) => {
      if (!name) return ''
      return name.replace(/比例/g, '')
    }

    const formatValue = (value) => {
      if (value === null || value === undefined) return '--'
      return value.toFixed(2) + '%'
    }

    const initChart = () => {
      if (!chartEl.value || !hasData.value) return

      if (chartInstance) {
        chartInstance.dispose()
      }

      chartInstance = echarts.init(chartEl.value)

      const hexToRgba = (hex, alpha) => {
        const clean = hex.replace('#', '')
        const num = parseInt(clean, 16)
        return `rgba(${(num >> 16) & 255}, ${(num >> 8) & 255}, ${num & 255}, ${alpha})`
      }

      // 统一柔和渐变 + 圆角堆叠柱状图
      const seriesData = series.value.map((serie, idx) => {
        const baseColor = getColor(serie.name)
        const isTop = idx === series.value.length - 1
        return {
          name: formatLegendName(serie.name),
          type: 'bar',
          stack: 'total',
          barMaxWidth: 38,
          barWidth: '46%',
          data: serie.data,
          itemStyle: {
            borderRadius: isTop ? [8, 8, 2, 2] : [2, 2, 2, 2],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: hexToRgba(baseColor, 0.86) },
              { offset: 1, color: hexToRgba(baseColor, 0.42) }
            ])
          },
          label: {
            show: true,
            position: 'inside',
            color: '#243041',
            fontSize: 10.5,
            fontWeight: 600,
            formatter: (params) => params.value > 15 ? params.value.toFixed(1) + '%' : ''
          }
        }
      })

      const option = {
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'axis',
          confine: true,
          backgroundColor: 'rgba(255, 255, 255, 0.94)',
          borderColor: 'rgba(130, 146, 174, 0.22)',
          borderWidth: 1,
          textStyle: { color: '#243041', fontSize: 12 },
          extraCssText: 'backdrop-filter: blur(12px); border-radius: 12px; box-shadow: 0 10px 28px rgba(36,48,65,0.12);',
          axisPointer: {
            type: 'shadow',
            shadowStyle: { color: 'rgba(107, 127, 215, 0.06)' }
          },
          formatter: (params) => {
            let result = `<div style="font-weight: 700; margin-bottom: 6px;">${params[0].axisValue}</div>`
            params.forEach(param => {
              result += `<div style="margin: 3px 0; display:flex; align-items:center; gap:6px;">
                <span style="display:inline-block;border-radius:50%;width:8px;height:8px;background-color:${getColor(param.seriesName)};"></span>
                <span>${param.seriesName}: <strong>${param.value?.toFixed(2) || '--'}%</strong></span>
              </div>`
            })
            return result
          }
        },
        legend: {
          data: series.value.map(s => formatLegendName(s.name)),
          bottom: 0,
          icon: 'circle',
          itemWidth: 8,
          itemHeight: 8,
          textStyle: { color: '#58697f', fontSize: 11 }
        },
        grid: {
          left: '3%',
          right: '4%',
          bottom: '16%',
          top: '16%',
          containLabel: true
        },
        xAxis: {
          type: 'category',
          data: categories.value,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: '#7d8fa6', fontSize: 10.5 }
        },
        yAxis: {
          type: 'value',
          name: '占比(%)',
          nameTextStyle: { color: '#8a9ab0', fontSize: 10.5 },
          max: 100,
          axisLabel: { color: '#8a9ab0', fontSize: 10.5, formatter: '{value}%' },
          splitLine: { lineStyle: { type: 'dashed', color: 'rgba(130, 146, 174, 0.16)' } }
        },
        series: seriesData
      }

      chartInstance.setOption(option)
    }

    onMounted(() => {
      nextTick(() => {
        initChart()
      })
    })

    watch(() => props.holderStructure, () => {
      nextTick(() => {
        initChart()
      })
    }, { deep: true })

    return {
      chartEl,
      categories,
      series,
      hasData,
      getColor,
      formatLegendName,
      formatValue
    }
  }
}
</script>

<style scoped>
.holder-structure-card {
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
}

.card-header h3 { margin: 0; color: var(--text-primary); font-size: 14.5px; font-weight: 700; }
.card-body { padding: 12px; flex: 1; overflow: hidden; display: flex; flex-direction: column; }
.holder-content { display: flex; flex-direction: column; gap: 12px; height: 100%; }
.chart-container { flex-shrink: 0; }
.holder-chart { width: 100%; height: 240px; }
.holder-table { flex: 1; overflow: auto; font-size: 12px; font-variant-numeric: tabular-nums; }
.holder-table table { width: 100%; border-collapse: collapse; }

.holder-table th,
.holder-table td {
  padding: 6px 8px;
  text-align: center;
  border-bottom: 1px solid var(--glass-border-subtle);
  color: var(--text-primary);
}

.holder-table th {
  background: var(--glass-bg-subtle);
  font-weight: 600;
  color: var(--text-secondary);
  position: sticky;
  top: 0;
}

.holder-table th .legend-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 6px;
}

.date-cell { font-weight: 600; color: var(--text-primary); }
.value-cell { color: var(--text-secondary); }
.no-data { text-align: center; padding: 40px; color: var(--text-tertiary); }

@media (max-width: 768px) {
  .holder-chart { height: 250px; }
  .holder-table th, .holder-table td { padding: 8px 10px; font-size: 12px; }
}
</style>
