<template>
  <div class="subscription-card">
    <div class="card-header">
      <h3>申购赎回情况</h3>
    </div>
    <div class="card-body">
      <div v-if="hasRedemptionData" class="subscription-content">
        <div ref="chartEl" class="subscription-chart"></div>
        <div class="subscription-table">
          <table>
            <thead>
              <tr>
                <th>日期</th>
                <th>期间申购(亿)</th>
                <th>期间赎回(亿)</th>
                <th>净申购(亿)</th>
                <th>总份额(亿)</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(item, index) in tableData" :key="index">
                <td>{{ item.date }}</td>
                <td class="buy">{{ item.buy }}</td>
                <td class="sell">{{ item.sell }}</td>
                <td :class="parseFloat(item.netBuy) >= 0 ? 'positive' : 'negative'">{{ item.netBuy }}</td>
                <td>{{ item.total }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div v-else class="no-data">
        <p>暂无申购赎回数据</p>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import * as echarts from '../../../shared/charts'

export default {
  name: 'FundSubscription',
  props: {
    subscriptionRedemption: {
      type: Object,
      default: () => ({})
    }
  },
  setup(props) {
    const chartEl = ref(null)
    let chartInstance = null

    const hasRedemptionData = computed(() => {
      const series = props.subscriptionRedemption?.series
      return series && Array.isArray(series) && series.length > 0
    })

    const tableData = computed(() => {
      const categories = props.subscriptionRedemption?.categories || []
      const series = props.subscriptionRedemption?.series || []
      
      const buyData = series.find(s => s.name === '期间申购')?.data || []
      const sellData = series.find(s => s.name === '期间赎回')?.data || []
      const totalData = series.find(s => s.name === '总份额')?.data || []
      
      return categories.map((date, index) => {
        const buy = buyData[index] ?? 0
        const sell = sellData[index] ?? 0
        return {
          date,
          buy: buy.toFixed(2),
          sell: sell.toFixed(2),
          netBuy: (buy - sell).toFixed(2),
          total: (totalData[index] ?? 0).toFixed(2)
        }
      })
    })

    const initChart = () => {
      if (!chartEl.value || !hasRedemptionData.value) return

      if (chartInstance) chartInstance.dispose()
      chartInstance = echarts.init(chartEl.value)

      const categories = props.subscriptionRedemption?.categories || []
      const series = props.subscriptionRedemption?.series || []
      
      const buyData = series.find(s => s.name === '期间申购')?.data || []
      const sellData = series.find(s => s.name === '期间赎回')?.data || []
      const totalData = series.find(s => s.name === '总份额')?.data || []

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
          }
        },
        legend: {
          data: ['期间申购', '期间赎回', '总份额'],
          bottom: 0,
          icon: 'circle',
          itemWidth: 8,
          itemHeight: 8,
          textStyle: { fontSize: 11, color: '#58697f' }
        },
        grid: {
          left: '3%',
          right: '4%',
          bottom: '14%',
          top: '16%',
          containLabel: true
        },
        xAxis: {
          type: 'category',
          data: categories,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: '#7d8fa6', fontSize: 11 }
        },
        yAxis: [
          {
            type: 'value',
            name: '申购/赎回(亿)',
            nameTextStyle: { color: '#8a9ab0', fontSize: 10.5 },
            position: 'left',
            axisLabel: { color: '#8a9ab0', fontSize: 10.5 },
            splitLine: { lineStyle: { type: 'dashed', color: 'rgba(130, 146, 174, 0.16)' } }
          },
          {
            type: 'value',
            name: '总份额(亿)',
            nameTextStyle: { color: '#8a9ab0', fontSize: 10.5 },
            position: 'right',
            axisLabel: { color: '#8a9ab0', fontSize: 10.5 },
            splitLine: { show: false }
          }
        ],
        series: [
          {
            name: '期间申购',
            type: 'bar',
            data: buyData,
            barMaxWidth: 30,
            barWidth: '22%',
            itemStyle: {
              borderRadius: [8, 8, 2, 2],
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: 'rgba(200, 107, 115, 0.86)' },
                { offset: 1, color: 'rgba(200, 107, 115, 0.30)' }
              ])
            }
          },
          {
            name: '期间赎回',
            type: 'bar',
            data: sellData,
            barMaxWidth: 30,
            barWidth: '22%',
            itemStyle: {
              borderRadius: [8, 8, 2, 2],
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: 'rgba(79, 154, 131, 0.86)' },
                { offset: 1, color: 'rgba(79, 154, 131, 0.30)' }
              ])
            }
          },
          {
            name: '总份额',
            type: 'line',
            smooth: true,
            yAxisIndex: 1,
            data: totalData,
            itemStyle: {
              color: '#6b7fd7',
              borderColor: '#ffffff',
              borderWidth: 2
            },
            lineStyle: {
              width: 2.2,
              color: '#6b7fd7'
            },
            symbol: 'circle',
            symbolSize: 7
          }
        ]
      }

      chartInstance.setOption(option)
    }

    onMounted(() => {
      nextTick(() => {
        initChart()
      })
    })

    watch(() => props.subscriptionRedemption, () => {
      nextTick(() => {
        initChart()
      })
    }, { deep: true })

    return {
      chartEl,
      hasRedemptionData,
      tableData
    }
  }
}
</script>

<style scoped>
.subscription-card {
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
.subscription-content { display: flex; flex-direction: column; gap: 12px; height: 100%; }
.subscription-chart { width: 100%; height: 220px; flex-shrink: 0; }
.subscription-table { flex: 1; overflow: auto; font-variant-numeric: tabular-nums; }
.subscription-table table { width: 100%; border-collapse: collapse; font-size: 12px; }

.subscription-table th,
.subscription-table td {
  padding: 8px 12px;
  text-align: center;
  border-bottom: 1px solid var(--glass-border-subtle);
  color: var(--text-primary);
}

.subscription-table th {
  background: var(--glass-bg-subtle);
  font-weight: 600;
  color: var(--text-secondary);
}

.subscription-table .buy { color: var(--up-color); }
.subscription-table .sell { color: var(--down-color); }
.subscription-table .positive { color: var(--up-color); font-weight: 700; }
.subscription-table .negative { color: var(--down-color); font-weight: 700; }

.no-data { display: flex; align-items: center; justify-content: center; height: 200px; color: var(--text-tertiary); }
</style>
