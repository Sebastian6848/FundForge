<template>
  <div class="market-overview-container">
    <!-- 1. 市场指数实时走势 (置顶 & 折线图) -->
    <div class="market-section" v-if="showSSE30Min">
      <div class="section-header">
        <div class="section-title-group">
          <span class="ui-icon-badge is-rose" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
              <path d="M3 17l5-5 4 4 7-8" />
              <path d="M15 8h4v4" />
            </svg>
          </span>
          <h3>市场指数实时走势</h3>
          <SegmentedControl
            v-model="activeTab"
            :items="tabs"
            aria-label="指数分时切换"
            size="sm"
          />
        </div>
        <span class="update-tag" v-if="updateTime">{{ updateTime.split(' ')[1] }} 更新</span>
      </div>
      <div class="chart-container sse-chart-container">
        <v-chart class="chart" :option="currentChartOption" autoresize v-if="hasCurrentData" />
        <div v-else class="empty-state">暂无数据 ({{ activeTabName }})</div>
      </div>
    </div>

    <!-- 2. 全球市场指数 (分组展示) -->
    <div class="market-section">
      <div class="section-header">
        <div class="section-title-group">
          <span class="ui-icon-badge" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="9" />
              <path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 0 0 18M12 3a14 14 0 0 1 0 18" />
            </svg>
          </span>
          <h3>全球行情</h3>
        </div>
        <button class="refresh-btn" @click="fetchAll" :disabled="loading" title="刷新全球行情" aria-label="刷新全球行情">
          <svg :class="{ 'spinning': loading }" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 12a9 9 0 1 1-2.64-6.36" />
            <path d="M21 3v6h-6" />
          </svg>
        </button>
      </div>

      <!-- 中国市场：A股 + 港股 -->
      <div class="market-sub-section">
        <h4 class="sub-title">
          <span class="sub-dot is-rose" aria-hidden="true"></span>
          中国市场
          <span class="sub-desc">A股 / 港股</span>
        </h4>
        <div class="index-grid china-grid" v-if="indices.china.length">
          <div v-for="item in indices.china" :key="item.name" class="index-card" :class="getUpDnClass(item.change_pct)">
            <div class="index-name">{{ item.name }}</div>
            <div class="index-price">{{ item.price }}</div>
            <div class="index-change">{{ item.change_pct }}</div>
          </div>
        </div>
      </div>

      <!-- 全球指数 -->
      <div class="market-sub-section">
        <h4 class="sub-title">
          <span class="sub-dot is-blue" aria-hidden="true"></span>
          全球指数
        </h4>
        <div class="index-grid global-grid" v-if="indices.global.length">
          <div v-for="item in indices.global" :key="item.name" class="index-card" :class="getUpDnClass(item.change_pct)">
            <div class="index-name">{{ item.name }}</div>
            <div class="index-price">{{ item.price }}</div>
            <div class="index-change">{{ item.change_pct }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- 3. 近7日A股成交量 (柱状图) -->
    <div class="market-section">
      <div class="section-header">
        <div class="section-title-group">
          <span class="ui-icon-badge is-violet" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
              <path d="M18 20V10M12 20V4M6 20v-6" />
            </svg>
          </span>
          <h3>近7日A股成交量</h3>
        </div>
      </div>
      <div class="chart-container volume-chart-container">
        <v-chart class="chart" :option="volumeOption" autoresize v-if="aVolume.length" />
        <div v-else class="empty-state">暂无成交量数据</div>
      </div>
    </div>

    <!-- 4. 实时贵金属 (点击查看历史走势) -->
    <div class="market-section">
      <div class="section-header">
        <div class="section-title-group">
          <span class="ui-icon-badge is-amber" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
              <polygon points="12 3 20 8.5 16.5 19 7.5 19 4 8.5 12 3" />
            </svg>
          </span>
          <h3>实时贵金属</h3>
        </div>
      </div>
      <div class="gold-grid" v-if="goldRealtime.length">
        <div
          v-for="item in goldRealtime"
          :key="item.name"
          class="gold-card"
          :class="{
            'up': item.change >= 0,
            'down': item.change < 0,
            'clickable': isGoldItem(item)
          }"
          @click="isGoldItem(item) && openGoldHistory(item)"
          :title="isGoldItem(item) ? '点击查看历史走势' : ''"
        >
          <div class="gold-name">
            {{ item.name }}
            <svg v-if="isGoldItem(item)" class="chart-hint-icon" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M3 17l5-5 4 4 7-8" />
            </svg>
          </div>
          <div class="gold-price">{{ item.price }} <span class="unit">{{ item.unit }}</span></div>
          <div class="gold-change">
            <span>{{ item.change >= 0 ? '+' : '' }}{{ item.change }}</span>
            <span class="pct">{{ item.change_pct }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 黄金历史走势弹窗 -->
    <Teleport to="body">
      <div v-if="goldModal.visible" class="gold-modal-overlay" @click.self="closeGoldHistory">
        <div class="gold-modal">
          <div class="gold-modal-header">
            <div class="section-title-group">
              <span class="ui-icon-badge is-amber" aria-hidden="true">
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M3 17l5-5 4 4 7-8" />
                </svg>
              </span>
              <h3>{{ goldModal.name }} — 近{{ goldDays }}日走势</h3>
            </div>
            <div class="gold-modal-controls">
              <select v-model="goldDays" class="days-select" @change="fetchGoldHistoryForModal">
                <option :value="7">7天</option>
                <option :value="10">10天</option>
                <option :value="30">30天</option>
              </select>
              <button class="modal-close-btn" @click="closeGoldHistory" aria-label="关闭弹窗">
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M18 6L6 18M6 6l12 12" />
                </svg>
              </button>
            </div>
          </div>
          <div class="gold-modal-body">
            <v-chart v-if="goldChartOption" class="gold-chart" :option="goldChartOption" autoresize />
            <div v-else class="empty-state">暂无历史数据</div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { marketAPI } from '../api'
import SegmentedControl from '../../../shared/components/SegmentedControl.vue'
import "../../../shared/charts"
import VChart from "vue-echarts"

export default {
  name: 'MarketOverview',
  components: { VChart, SegmentedControl },
  props: {
    showGoldHistory: { type: Boolean, default: true },
    showSSE30Min: { type: Boolean, default: true },
    autoRefresh: { type: Boolean, default: true },
    refreshInterval: { type: Number, default: 60000 }
  },
  setup(props) {
    const loading = ref(false)
    const isDark = ref(document.documentElement.getAttribute('data-theme') === 'dark')
    let themeObserver = null
    const marketIndex = ref([])
    const goldRealtime = ref([])
    const goldHistory = ref([])
    const aVolume = ref([])
    const updateTime = ref('')
    let refreshTimer = null

    const goldModal = ref({ visible: false, name: '', code: '' })
    const goldDays = ref(10)
    const goldModalHistory = ref([])

    const goldChartOption = computed(() => {
      const data = goldModalHistory.value
      if (!data.length) return null
      const dates = data.map(i => i.date.slice(5))
      const chinaGold = data.map(i => parseFloat(i.china_gold_price) || null)
      const zhoudafu = data.map(i => parseFloat(i.zhoudafu_price) || null)
      const dark = isDark.value
      return {
        backgroundColor: 'transparent',
        grid: { top: 24, right: 20, bottom: 32, left: 55, containLabel: false },
        tooltip: {
          trigger: 'axis',
          backgroundColor: dark ? 'rgba(10, 22, 19, 0.92)' : 'rgba(255, 255, 255, 0.92)',
          borderColor: dark ? 'rgba(130, 232, 194, 0.22)' : 'rgba(18, 52, 102, 0.10)',
          borderWidth: 1,
          textStyle: { color: dark ? '#f2f7f5' : '#0d264a', fontSize: 12 },
          extraCssText: 'backdrop-filter: blur(16px) saturate(160%); border-radius: 14px; box-shadow: 0 12px 30px rgba(0,0,0,0.16);',
          formatter: (params) => {
            const idx = params[0]?.dataIndex
            if (idx == null) return ''
            const d = data[idx]
            return `<b>${d.date}</b><br/>
              中国黄金: ${d.china_gold_price} (${d.china_gold_change})<br/>
              周大福: ${d.zhoudafu_price} (${d.zhoudafu_change})`
          }
        },
        legend: {
          data: ['中国黄金', '周大福'],
          bottom: 0,
          textStyle: { fontSize: 12, color: dark ? '#a8c4ba' : '#435a7a' }
        },
        xAxis: {
          type: 'category',
          data: dates,
          axisLabel: { color: dark ? '#6e8e84' : '#788ea9', fontSize: 10 },
          axisLine: { lineStyle: { color: dark ? 'rgba(130,232,194,0.14)' : 'rgba(112,144,192,0.20)' } },
          axisTick: { show: false }
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: { lineStyle: { type: 'dashed', color: dark ? 'rgba(130,232,194,0.09)' : 'rgba(112,144,192,0.16)' } },
          axisLabel: { color: dark ? '#6e8e84' : '#788ea9', fontSize: 10 }
        },
        series: [
          {
            name: '中国黄金',
            data: chinaGold,
            type: 'line',
            smooth: true,
            symbol: 'circle',
            symbolSize: 4,
            lineStyle: { width: 2.2, color: '#c69253' },
            itemStyle: { color: '#c69253' }
          },
          {
            name: '周大福',
            data: zhoudafu,
            type: 'line',
            smooth: true,
            symbol: 'circle',
            symbolSize: 4,
            lineStyle: { width: 2.2, color: '#6b7fd7' },
            itemStyle: { color: '#6b7fd7' }
          }
        ]
      }
    })

    const openGoldHistory = async (item) => {
      goldModal.value = { visible: true, name: item.name, code: item.code || '' }
      document.body.style.overflow = 'hidden'
      await fetchGoldHistoryForModal()
    }

    const closeGoldHistory = () => {
      goldModal.value = { visible: false, name: '', code: '' }
      document.body.style.overflow = ''
    }

    const isGoldItem = (item) => item.name && (item.name.includes('黄金') || item.name.includes('金'))

    const fetchGoldHistoryForModal = async () => {
      try {
        const res = await marketAPI.getGoldHistory(goldDays.value)
        if (res.data.success) goldModalHistory.value = res.data.data
      } catch (e) {
        console.error('获取黄金历史失败:', e)
      }
    }

    const indicesIntraday = ref({ sh: [], sz: [], hs300: [] })
    const activeTab = ref('sh')
    const tabs = [
      { value: 'sh', label: '上证指数' },
      { value: 'sz', label: '深证成指' },
      { value: 'hs300', label: '沪深300' }
    ]

    const activeTabName = computed(() => tabs.find(t => t.value === activeTab.value)?.label || '')
    const hasCurrentData = computed(() => indicesIntraday.value[activeTab.value]?.length > 0)

    const indices = computed(() => {
      const all = marketIndex.value
      const chinaNames = ['上证指数','深证成指','创业板指','科创50','沪深300','上证50','中证500','中小100','恒生指数','国企指数','恒生科技']
      const globalNames = ['纳斯达克','纳斯达克100','道琼斯','标普500','日经225','韩国综合','英国富时100','德国DAX','法国CAC40','印度SENSEX']
      return {
        china: all.filter(i => i.market === 'A股' || i.market === '港股' || chinaNames.some(n => i.name.includes(n))),
        global: all.filter(i => i.market === '全球' || i.market === '美股' || globalNames.some(n => i.name.includes(n)))
      }
    })

    const currentChartOption = computed(() => {
      const data = indicesIntraday.value[activeTab.value]
      if (!data || !data.length) return {}
      const times = data.map(i => i.time)
      const prices = data.map(i => parseFloat(i.price))
      const basePrice = prices[0]
      const isUp = prices[prices.length - 1] >= basePrice
      const color = isUp ? '#c86b73' : '#4f9a83'
      const dark = isDark.value
      return {
        backgroundColor: 'transparent',
        grid: { top: 12, right: 12, bottom: 22, left: 50, containLabel: false },
        tooltip: {
          trigger: 'axis',
          backgroundColor: dark ? 'rgba(10, 22, 19, 0.92)' : 'rgba(255, 255, 255, 0.92)',
          borderColor: dark ? 'rgba(130, 232, 194, 0.22)' : 'rgba(18, 52, 102, 0.10)',
          borderWidth: 1,
          textStyle: { color: dark ? '#f2f7f5' : '#0d264a', fontSize: 12 },
          extraCssText: 'backdrop-filter: blur(16px) saturate(160%); border-radius: 14px; box-shadow: 0 12px 30px rgba(0,0,0,0.16);',
          formatter: (params) => {
            const p = params[0]
            if (!p) return ''
            const item = data[p.dataIndex]
            const pctText = item.change_pct && item.change_pct !== '0.00%' ? ` (${item.change_pct})` : ''
            const changeText = item.change && item.change !== '0' && item.change !== '+0' ? `${item.change}${pctText}` : pctText.replace(/[()]/g, '')
            return `
              <div style="color:${dark ? '#6e8e84' : '#788ea9'};margin-bottom:2px;">${item.time}</div>
              <div style="font-weight:700;font-size:14px;color:${color}">${item.price}</div>
              ${changeText ? `<div style="color:${color}">${changeText}</div>` : ''}
              <div style="color:${dark ? '#a8c4ba' : '#435a7a'};margin-top:2px;">量: ${item.volume}</div>
            `
          }
        },
        xAxis: {
          type: 'category',
          data: times,
          axisLine: { lineStyle: { color: dark ? 'rgba(130,232,194,0.14)' : 'rgba(112,144,192,0.20)' } },
          axisLabel: { color: dark ? '#6e8e84' : '#788ea9', fontSize: 10 },
          axisTick: { show: false }
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: { lineStyle: { type: 'dashed', color: dark ? 'rgba(130,232,194,0.09)' : 'rgba(112,144,192,0.16)' } },
          axisLabel: { color: dark ? '#6e8e84' : '#788ea9', fontSize: 10 }
        },
        series: [{
          data: prices,
          type: 'line',
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2.2, color: color },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: isUp ? 'rgba(200,107,115,0.22)' : 'rgba(79,154,131,0.22)' },
                { offset: 1, color: isUp ? 'rgba(200,107,115,0.01)' : 'rgba(79,154,131,0.01)' }
              ]
            }
          }
        }]
      }
    })

    const volumeOption = computed(() => {
      if (!aVolume.value.length) return {}
      const dates = aVolume.value.map(i => formatDate(i.date))
      const values = aVolume.value.map(i => parseFloat(i.total.replace('亿', '')))
      const dark = isDark.value
      return {
        backgroundColor: 'transparent',
        grid: { top: 28, right: 12, bottom: 20, left: 10, containLabel: true },
        tooltip: {
          trigger: 'axis',
          backgroundColor: dark ? 'rgba(10, 22, 19, 0.92)' : 'rgba(255, 255, 255, 0.92)',
          borderColor: dark ? 'rgba(130, 232, 194, 0.22)' : 'rgba(18, 52, 102, 0.10)',
          borderWidth: 1,
          textStyle: { color: dark ? '#f2f7f5' : '#0d264a', fontSize: 12 },
          extraCssText: 'backdrop-filter: blur(16px) saturate(160%); border-radius: 14px; box-shadow: 0 12px 30px rgba(0,0,0,0.16);',
          formatter: (params) => {
            const idx = params[0].dataIndex
            const item = aVolume.value[idx]
            return `<b>${item.date}</b><br/>总成交: ${item.total}<br/>沪: ${item.shanghai}<br/>深: ${item.shenzhen}<br/>北: ${item.beijing}`
          }
        },
        xAxis: {
          type: 'category',
          data: dates,
          axisLine: { show: false },
          axisLabel: { color: dark ? '#6e8e84' : '#788ea9', fontSize: 11 },
          axisTick: { show: false }
        },
        yAxis: {
          type: 'value',
          axisLabel: { color: dark ? '#6e8e84' : '#788ea9', fontSize: 10 },
          splitLine: { lineStyle: { type: 'dashed', color: dark ? 'rgba(130,232,194,0.09)' : 'rgba(112,144,192,0.16)' } }
        },
        series: [{
          data: values,
          type: 'bar',
          barMaxWidth: 42,
          barWidth: '44%',
          itemStyle: {
            color: {
              type: 'linear',
              x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: dark ? 'rgba(69, 209, 163, 0.86)' : 'rgba(59, 111, 216, 0.84)' },
                { offset: 1, color: dark ? 'rgba(69, 209, 163, 0.18)' : 'rgba(59, 111, 216, 0.22)' }
              ]
            },
            borderRadius: [8, 8, 2, 2]
          },
          label: {
            show: true,
            position: 'top',
            formatter: '{c}亿',
            color: dark ? '#a8c4ba' : '#435a7a',
            fontSize: 10.5,
            fontWeight: 600
          }
        }]
      }
    })

    const fetchOverview = async () => {
      const response = await marketAPI.getOverview()
      if (response.data.success) {
        const data = response.data
        if (data.market_index?.success) marketIndex.value = data.market_index.data
        if (data.gold_realtime?.success) goldRealtime.value = data.gold_realtime.data
        if (data.a_volume_7days?.success) aVolume.value = data.a_volume_7days.data.slice().reverse()
        updateTime.value = data.update_time
      }
    }

    const fetchIntraday = async () => {
      const intradayRes = await marketAPI.getIndicesIntraday()
      if (intradayRes.data.success) indicesIntraday.value = intradayRes.data.data
    }

    const fetchAll = async () => {
      loading.value = true
      try {
        const [overviewResult, intradayResult] = await Promise.allSettled([fetchOverview(), fetchIntraday()])
        if (overviewResult.status === 'rejected') console.error(overviewResult.reason)
        if (intradayResult.status === 'rejected') console.error(intradayResult.reason)
      } finally {
        loading.value = false
      }
    }

    const getChangeClass = (change) => {
      if (!change) return ''
      return String(change).startsWith('-') ? 'down' : 'up'
    }

    const getUpDnClass = (pct) => {
      if (!pct) return ''
      const val = parseFloat(pct)
      if (isNaN(val) || val === 0) return ''
      return pct.startsWith('-') ? 'down' : 'up'
    }

    const formatDate = (dateStr) => {
      if (!dateStr) return ''
      const parts = dateStr.split('-')
      return parts.length >= 3 ? `${parts[1]}-${parts[2]}` : dateStr
    }

    onMounted(() => {
      fetchAll()
      themeObserver = new MutationObserver(() => {
        isDark.value = document.documentElement.getAttribute('data-theme') === 'dark'
      })
      themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
      if (props.autoRefresh) refreshTimer = setInterval(fetchAll, props.refreshInterval)
    })

    onUnmounted(() => {
      if (refreshTimer) clearInterval(refreshTimer)
      themeObserver?.disconnect()
    })

    return {
      loading, fetchAll,
      marketIndex, indices,
      goldRealtime, goldModal, goldDays, goldModalHistory, goldChartOption,
      openGoldHistory, closeGoldHistory, isGoldItem, fetchGoldHistoryForModal,
      aVolume, updateTime,
      formatDate, getChangeClass, getUpDnClass,
      volumeOption,
      tabs, activeTab, activeTabName, hasCurrentData, currentChartOption
    }
  }
}
</script>

<style scoped>
.market-overview-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.market-section {
  background: var(--glass-bg-card);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 18px 20px;
  box-shadow: var(--shadow-glass);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--glass-border-subtle);
  padding-bottom: 10px;
}

.section-title-group {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.section-header h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
  letter-spacing: -0.25px;
}

.sub-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  display: inline-block;
}

.sub-dot.is-rose { background: var(--up-color); box-shadow: 0 0 0 3px var(--up-bg); }
.sub-dot.is-blue { background: var(--accent-primary); box-shadow: 0 0 0 3px var(--accent-primary-soft); }

.chart-hint-icon {
  margin-left: 3px;
  vertical-align: -1px;
  opacity: 0.72;
}

.sse-chart-container { height: 215px; }

.market-sub-section { margin-bottom: 16px; }
.market-sub-section:last-child { margin-bottom: 0; }

.sub-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  margin: 0 0 10px 2px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.sub-desc {
  color: var(--text-tertiary);
  font-size: 12px;
  font-weight: 400;
}

.index-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
  gap: 10px;
}

.china-grid { grid-template-columns: repeat(auto-fit, minmax(112px, 1fr)); }
.global-grid { grid-template-columns: repeat(auto-fill, minmax(116px, 1fr)); }

.index-card {
  padding: 13px 10px;
  border-radius: var(--radius-md);
  text-align: center;
  background-color: rgba(255, 255, 255, 0.30);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-field);
  transition: transform 0.22s cubic-bezier(0.28, 1.18, 0.38, 1), background-color 0.2s ease, box-shadow 0.22s ease;
}

html[data-theme="dark"] .index-card {
  background-color: rgba(255, 255, 255, 0.08);
}

.index-card:hover {
  transform: translateY(-2.5px);
  box-shadow:
    inset 0 1.5px 0 rgba(255, 255, 255, 0.96),
    inset 0 -1px 0 rgba(255, 255, 255, 0.4),
    0 12px 24px -8px rgba(20, 40, 80, 0.16);
}

.index-card.up { background-color: var(--up-bg); border-color: var(--up-border); }
.index-card.down { background-color: var(--down-bg); border-color: var(--down-border); }

.index-name {
  font-size: 12px;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 5px;
}

.index-price {
  font-weight: 700;
  font-size: 1.08rem;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.3px;
}

.index-card.up .index-price,
.index-card.up .index-change { color: var(--up-color); }
.index-card.down .index-price,
.index-card.down .index-change { color: var(--down-color); }

.index-change {
  font-size: 12px;
  font-weight: 600;
  margin-top: 3px;
  font-variant-numeric: tabular-nums;
}

.volume-chart-container { height: 220px; }

.gold-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 12px;
}

.gold-card {
  padding: 15px 16px;
  background-image: var(--tint-amber);
  border: 1px solid var(--warning-border);
  border-radius: var(--radius-md);
  text-align: center;
  box-shadow: var(--shadow-field);
  transition: transform 0.22s cubic-bezier(0.28, 1.18, 0.38, 1), box-shadow 0.22s ease;
}

.gold-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 6px;
}

.gold-price {
  font-weight: 700;
  font-size: 1.25rem;
  color: var(--warning-color);
  font-variant-numeric: tabular-nums;
}

.gold-price .unit {
  font-size: 0.72em;
  font-weight: 500;
  color: var(--text-tertiary);
}

.gold-change {
  font-size: 12px;
  font-weight: 600;
  margin-top: 6px;
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 6px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.gold-change .pct { padding: 2px 8px; border-radius: var(--radius-pill); }
.gold-card.up .pct { background: var(--up-bg); color: var(--up-color); }
.gold-card.down .pct { background: var(--down-bg); color: var(--down-color); }

.gold-modal-overlay {
  position: fixed; inset: 0; z-index: 9999;
  background: var(--glass-bg-overlay);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  display: flex; align-items: center; justify-content: center;
  padding: 24px;
  animation: fadeIn 0.2s ease;
}
@keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }

.gold-modal {
  background: var(--glass-bg-card-strong);
  backdrop-filter: var(--glass-blur-lg);
  -webkit-backdrop-filter: var(--glass-blur-lg);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-xl);
  width: 100%; max-width: 680px; max-height: 80vh;
  display: flex; flex-direction: column;
  box-shadow: var(--shadow-lg);
  animation: slideUp 0.25s ease;
}
@keyframes slideUp { from { opacity: 0; transform: translateY(24px); } to { opacity: 1; transform: translateY(0); } }

.gold-modal-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 20px; border-bottom: 1px solid var(--glass-border-subtle);
}
.gold-modal-header h3 { margin: 0; font-size: 16px; color: var(--text-primary); }
.gold-modal-controls { display: flex; align-items: center; gap: 10px; }

.days-select {
  padding: 5px 12px;
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-pill);
  font-size: 12px;
  background: var(--glass-bg-subtle);
  color: var(--text-primary);
  cursor: pointer;
}

.modal-close-btn {
  width: 32px; height: 32px;
  display: flex; align-items: center; justify-content: center;
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-pill);
  background: var(--glass-bg-subtle);
  font-size: 14px; color: var(--text-secondary);
  cursor: pointer; transition: all 0.15s;
}
.modal-close-btn:hover { background: var(--glass-bg-hover); color: var(--text-primary); }

.gold-modal-body { padding: 20px; flex: 1; min-height: 320px; }
.gold-chart { width: 100%; height: 380px; }

.gold-card.clickable { cursor: pointer; }
.gold-card.clickable:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); }

.refresh-btn, .toggle-btn {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-pill);
  background-color: var(--lg-field-glass);
  border: 1px solid var(--lg-field-outline);
  box-shadow: var(--shadow-field);
  cursor: pointer;
  color: var(--accent-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.2s ease, transform 0.16s ease, box-shadow 0.2s ease;
}

.refresh-btn:hover, .toggle-btn:hover {
  background-color: var(--lg-field-glass-active);
  transform: translateY(-1px);
}

.empty-state {
  text-align: center;
  color: var(--text-tertiary);
  padding: 20px;
  font-size: 0.9em;
}

.chart { height: 100%; width: 100%; }

.update-tag {
  font-size: 11px;
  font-weight: 500;
  color: var(--text-tertiary);
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  padding: 3px 10px;
  border-radius: var(--radius-pill);
  font-variant-numeric: tabular-nums;
}
</style>
