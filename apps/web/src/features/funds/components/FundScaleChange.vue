<template>
  <div class="fund-scale-card">
    <div class="card-header">
      <h3>基金规模变动</h3>
    </div>
    <div class="card-body">
      <div v-if="hasData" class="scale-content">
        <div ref="chartEl" class="scale-chart"></div>
        <div class="scale-table">
          <table>
            <thead>
              <tr>
                <th>日期</th>
                <th>规模(亿元)</th>
                <th>环比变化</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(item, index) in tableData" :key="index">
                <td>{{ categories[index] }}</td>
                <td class="scale-value">{{ item.y }}</td>
                <td class="mom-value" :class="getMomClass(item.mom)">
                  {{ item.mom }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div v-else class="no-data">
        <p>暂无规模变动数据</p>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import * as echarts from '../../../shared/charts'

export default {
  name: 'FundScaleChange',
  props: {
    fluctuationScale: {
      type: Object,
      default: () => ({})
    }
  },
  setup(props) {
    const chartEl = ref(null)
    let chartInstance = null

    const categories = computed(() => props.fluctuationScale?.categories || [])
    const tableData = computed(() => props.fluctuationScale?.series || [])
    const hasData = computed(() => categories.value.length > 0 && tableData.value.length > 0)

    const getMomClass = (mom) => {
      if (!mom || mom === '--') return ''
      const value = parseFloat(mom)
      return value > 0 ? 'positive' : value < 0 ? 'negative' : ''
    }

    const initChart = () => {
      if (!chartEl.value || !hasData.value) return

      if (chartInstance) {
        chartInstance.dispose()
      }

      chartInstance = echarts.init(chartEl.value)

      const scaleData = tableData.value.map(item => item.y)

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
          formatter: (params) => {
            const index = params[0].dataIndex
            const mom = tableData.value[index]?.mom || '--'
            return `
              <div style="font-weight: 700; margin-bottom: 6px;">${params[0].axisValue}</div>
              <div>规模: <strong>${params[0].value}亿元</strong></div>
              <div>环比: <strong>${mom}</strong></div>
            `
          }
        },
        grid: {
          left: '3%',
          right: '4%',
          bottom: '14%',
          top: '20%',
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
          name: '规模(亿元)',
          nameTextStyle: { color: '#8a9ab0', fontSize: 10.5 },
          axisLabel: { color: '#8a9ab0', fontSize: 10.5, formatter: '{value}' },
          splitLine: { lineStyle: { type: 'dashed', color: 'rgba(130, 146, 174, 0.16)' } }
        },
        series: [{
          name: '基金规模',
          type: 'bar',
          barMaxWidth: 38,
          barWidth: '46%',
          data: scaleData,
          itemStyle: {
            borderRadius: [8, 8, 2, 2],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(107, 127, 215, 0.88)' },
              { offset: 1, color: 'rgba(107, 127, 215, 0.30)' }
            ])
          },
          label: {
            show: true,
            position: 'top',
            color: '#58697f',
            fontSize: 10.5,
            fontWeight: 600,
            formatter: '{c}亿'
          }
        }]
      }

      chartInstance.setOption(option)
    }

    onMounted(() => {
      nextTick(() => {
        initChart()
      })
    })

    watch(() => props.fluctuationScale, () => {
      nextTick(() => {
        initChart()
      })
    }, { deep: true })

    return {
      chartEl,
      categories,
      tableData,
      hasData,
      getMomClass
    }
  }
}
</script>

<style scoped>
.fund-scale-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.card-header {
  background: transparent;
  border-bottom: 1px solid var(--glass-border-subtle);
  color: var(--text-primary);
  padding: 13px 16px;
  flex-shrink: 0;
}

.card-header h3 { margin: 0; font-size: 14.5px; font-weight: 700; color: var(--text-primary); }
.card-body { padding: 12px; flex: 1; overflow: hidden; display: flex; flex-direction: column; }
.scale-content { display: flex; flex-direction: column; gap: 12px; height: 100%; }
.scale-chart { width: 100%; height: 240px; flex-shrink: 0; }
.scale-table { flex: 1; overflow: auto; font-size: 12px; font-variant-numeric: tabular-nums; }
.scale-table table { width: 100%; border-collapse: collapse; }

.scale-table th,
.scale-table td {
  padding: 6px 8px;
  text-align: center;
  border-bottom: 1px solid var(--glass-border-subtle);
  color: var(--text-primary);
}

.scale-table th {
  background: var(--glass-bg-subtle);
  font-weight: 600;
  color: var(--text-secondary);
  position: sticky;
  top: 0;
}

.scale-value { font-weight: 700; color: var(--text-primary); }
.mom-value { font-weight: 600; }
.mom-value.positive { color: var(--up-color); }
.mom-value.negative { color: var(--down-color); }
.no-data { display: flex; align-items: center; justify-content: center; height: 100%; color: var(--text-tertiary); }
</style>
