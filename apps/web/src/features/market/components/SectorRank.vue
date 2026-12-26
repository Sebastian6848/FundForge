<!-- 行业板块排行组件 -->
<template>
  <div class="sector-rank-container">
    <div class="section-header">
      <div style="display:flex;align-items:center;gap:8px;min-width:0;">
        <span class="ui-icon-badge is-mint" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="7" height="7" rx="1.5" />
            <rect x="14" y="3" width="7" height="7" rx="1.5" />
            <rect x="3" y="14" width="7" height="7" rx="1.5" />
            <rect x="14" y="14" width="7" height="7" rx="1.5" />
          </svg>
        </span>
        <h3>行业板块排行</h3>
      </div>
      <input
        v-model.trim="keyword"
        class="search-input header-search"
        placeholder="搜索板块名称或代码..."
      />
      <button class="refresh-btn" @click="fetchSectors" :disabled="loading" title="刷新板块数据" aria-label="刷新板块数据">
        <svg :class="{ 'spinning': loading }" viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 12a9 9 0 1 1-2.64-6.36" />
          <path d="M21 3v6h-6" />
        </svg>
      </button>
      <button
        class="expand-btn"
        @click="openSectorModal()"
        :disabled="!sectors.length"
        title="放大查看板块排行"
        aria-label="放大查看板块排行"
      >
        <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
        </svg>
      </button>
    </div>
    <div class="filter-panel">
      <div class="filter-row">
        <select v-model="sortBy" class="sort-select">
          <option value="change_desc">涨跌幅 ↓</option>
          <option value="change_asc">涨跌幅 ↑</option>
          <option value="inflow_desc">主力净流入 ↓</option>
          <option value="inflow_asc">主力净流入 ↑</option>
          <option value="name">按名称</option>
        </select>
        <select v-model="changeFilter" class="sort-select">
          <option value="all">全部涨跌</option>
          <option value="up">上涨</option>
          <option value="down">下跌</option>
          <option value="flat">平盘</option>
        </select>
        <select v-model="flowFilter" class="sort-select">
          <option value="all">全部资金</option>
          <option value="inflow">主力流入</option>
          <option value="outflow">主力流出</option>
        </select>
      </div>
      <div class="market-stats" v-if="sectors.length">
        <span class="stat-chip total">{{ isFromCache ? '缓存数据' : '实时数据' }} {{ sectors.length }}</span>
        <span class="stat-chip up">上涨 {{ upCount }}</span>
        <span class="stat-chip flat">平盘 {{ flatCount }}</span>
        <span class="stat-chip down">下跌 {{ downCount }}</span>
      </div>
    </div>
    
    <div v-if="loading && !sectors.length" class="loading-state">
      <span class="loading-spinner"></span>
      <span>加载中...</span>
    </div>
    
    <div v-else-if="error" class="error-state">
      <span>{{ error }}</span>
      <button @click="fetchSectors">重试</button>
    </div>
    
    <div v-else class="sector-content">
      <!-- 涨跌分布概览 -->
      <div class="overview-bar" v-if="sectors.length">
        <div class="bar-section up" :style="{ width: upPercent + '%' }">
          <span v-if="upCount">{{ upCount }}</span>
        </div>
        <div class="bar-section flat" :style="{ width: flatPercent + '%' }">
          <span v-if="flatCount">{{ flatCount }}</span>
        </div>
        <div class="bar-section down" :style="{ width: downPercent + '%' }">
          <span v-if="downCount">{{ downCount }}</span>
        </div>
      </div>
      
      <!-- 板块列表 -->
      <div class="sector-list">
        <div 
          v-for="(sector, index) in displayedSectors" 
          :key="sector.name"
          class="sector-item"
          :class="{ 
            'up': sector.raw_change > 0,
            'down': sector.raw_change < 0
          }"
          @click="openSectorModal(sector)"
        >
          <div class="sector-rank">{{ pageStart + index + 1 }}</div>
          <div class="sector-info">
            <div class="sector-name">{{ sector.name }}</div>
            <div class="sector-flow">
              <span class="label">主力:</span>
              <span :class="getFlowClass(sector.main_inflow)">{{ sector.main_inflow }}</span>
            </div>
          </div>
          <div class="sector-change" :class="{ 'up': sector.raw_change > 0, 'down': sector.raw_change < 0 }">
            {{ sector.change_pct }}
          </div>
        </div>
      </div>
      
      <div v-if="!displayedSectors.length" class="empty-filter">没有匹配的板块</div>

      <div v-if="filteredSectors.length > pageSize" class="pagination">
        <button class="page-btn" @click="currentPage = 1" :disabled="currentPage === 1">首页</button>
        <button class="page-btn" @click="currentPage -= 1" :disabled="currentPage === 1">上一页</button>
        <span class="page-info">第 {{ currentPage }} / {{ totalPages }} 页</span>
        <button class="page-btn" @click="currentPage += 1" :disabled="currentPage === totalPages">下一页</button>
      </div>
    </div>
    
    <div v-if="updateTime" class="update-time">
      <span v-if="isFromCache" class="data-source-badge stale" title="数据来自本地缓存，非实时行情">
        📦 本地缓存
      </span>
      <span v-if="dataDate" class="data-date" title="数据对应的交易日">
        {{ isStale ? '📅' : '' }} {{ dataDate }}
      </span>
      <span class="last-refresh">上次刷新 {{ updateTime.slice(-8) }}</span>
    </div>

    <Teleport to="body">
      <div v-if="modalVisible" class="sector-modal-overlay" @click.self="closeSectorModal">
        <div class="sector-modal">
          <div class="modal-header">
            <div>
              <h3>行业板块排行</h3>
              <p>
                {{ dataDate || '最新数据' }}
                <span>上涨 {{ upCount }}</span>
                <span>下跌 {{ downCount }}</span>
                <span>共 {{ filteredSectors.length }} 个</span>
              </p>
            </div>
            <button class="modal-close" @click="closeSectorModal">×</button>
          </div>

          <div class="modal-overview overview-bar" v-if="sectors.length">
            <div class="bar-section up" :style="{ width: upPercent + '%' }">
              <span v-if="upCount">{{ upCount }}</span>
            </div>
            <div class="bar-section flat" :style="{ width: flatPercent + '%' }">
              <span v-if="flatCount">{{ flatCount }}</span>
            </div>
            <div class="bar-section down" :style="{ width: downPercent + '%' }">
              <span v-if="downCount">{{ downCount }}</span>
            </div>
          </div>

          <div class="modal-sector-list">
            <div
              v-for="(sector, index) in filteredSectors"
              :key="`modal-${sector.name}`"
              class="modal-sector-item"
              :class="{
                up: sector.raw_change > 0,
                down: sector.raw_change < 0,
                selected: selectedSector?.name === sector.name
              }"
            >
              <div class="modal-rank">{{ index + 1 }}</div>
              <div class="modal-sector-main">
                <div class="modal-sector-name">{{ sector.name }}</div>
                <div class="modal-sector-flow">
                  主力净流入 <span :class="getFlowClass(sector.main_inflow)">{{ sector.main_inflow }}</span>
                </div>
              </div>
              <div class="modal-sector-change" :class="{ up: sector.raw_change > 0, down: sector.raw_change < 0 }">
                {{ sector.change_pct }}
              </div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { marketAPI } from '../api'

export default {
  name: 'SectorRank',
  props: {
    limit: {
      type: Number,
      default: 90
    },
    autoRefresh: {
      type: Boolean,
      default: true
    },
    refreshInterval: {
      type: Number,
      default: 300000 // 5分钟
    }
  },
  setup(props) {
    const sectors = ref([])
    const loading = ref(false)
    const error = ref(null)
    const updateTime = ref('')
    const dataDate = ref('')
    const isStale = ref(false)
    const isPartial = ref(false)
    const dataSource = ref('')
    const keyword = ref('')
    const sortBy = ref('change_desc')
    const changeFilter = ref('all')
    const flowFilter = ref('all')
    const modalVisible = ref(false)
    const selectedSector = ref(null)
    const pageSize = 20
    const currentPage = ref(1)
    let refreshTimer = null
    
    const fetchSectors = async () => {
      loading.value = true
      error.value = null

      try {
        // 统一通过后端 API 获取板块数据
        // 后端内部：East Money → akshare 同花顺 → 文件缓存（自动降级）
        const response = await marketAPI.getSectorRank(props.limit)
        if (response.data.success && response.data.data?.length) {
          applySectorData(response.data.data, {
            update_time: response.data.update_time,
            data_date: response.data.data_date || '',
            is_stale: !!response.data.is_stale,
            is_partial: !!response.data.is_partial,
            source: response.data.source || 'backend'
          })
          return
        }

        // 后端返回失败但可能有部分数据
        if (response.data.data?.length) {
          applySectorData(response.data.data, {
            update_time: response.data.update_time || '',
            data_date: response.data.data_date || '',
            is_stale: !!response.data.is_stale,
            is_partial: true,
            source: 'backend_partial'
          })
          return
        }

        clearSectorData()
        error.value = response.data.error || '外部行情源暂不可用，暂无可展示的板块排行'
      } catch (e) {
        clearSectorData()
        error.value = '外部行情源连接失败，请稍后重试'
        console.error('获取板块排行失败:', e)
      } finally {
        loading.value = false
      }
    }

    const applySectorData = (rows, meta = {}) => {
      sectors.value = rows
      updateTime.value = meta.update_time || ''
      dataDate.value = meta.data_date || ''
      isStale.value = !!meta.is_stale
      isPartial.value = !!meta.is_partial
      dataSource.value = meta.source || ''
      currentPage.value = 1
    }

    const clearSectorData = () => {
      sectors.value = []
      updateTime.value = ''
      dataDate.value = ''
      isStale.value = false
      isPartial.value = false
      dataSource.value = ''
      currentPage.value = 1
    }

    const isFromCache = computed(() => {
      return dataSource.value === 'file_cache' || dataSource.value === 'stale_cache'
    })
    
    const filteredSectors = computed(() => {
      const q = keyword.value.trim().toLowerCase()
      // 1) 筛选
      let result = sectors.value.filter(sector => {
        if (q && !String(sector.name || '').toLowerCase().includes(q)) return false
        if (changeFilter.value === 'up' && !(sector.raw_change > 0)) return false
        if (changeFilter.value === 'down' && !(sector.raw_change < 0)) return false
        if (changeFilter.value === 'flat' && sector.raw_change !== 0) return false
        if (flowFilter.value === 'inflow' && !(sector.raw_main_inflow > 0)) return false
        if (flowFilter.value === 'outflow' && !(sector.raw_main_inflow < 0)) return false
        return true
      })
      // 2) 排序
      const sortFn = {
        change_desc: (a, b) => b.raw_change - a.raw_change,
        change_asc:  (a, b) => a.raw_change - b.raw_change,
        inflow_desc: (a, b) => b.raw_main_inflow - a.raw_main_inflow,
        inflow_asc:  (a, b) => a.raw_main_inflow - b.raw_main_inflow,
        name: (a, b) => String(a.name).localeCompare(String(b.name), 'zh'),
      }
      const fn = sortFn[sortBy.value] || sortFn.change_desc
      return result.sort(fn)
    })

    const totalPages = computed(() => Math.max(1, Math.ceil(filteredSectors.value.length / pageSize)))
    const pageStart = computed(() => (currentPage.value - 1) * pageSize)
    const displayedSectors = computed(() => {
      return filteredSectors.value.slice(pageStart.value, pageStart.value + pageSize)
    })
    
    // 涨跌分布统计
    const upCount = computed(() => sectors.value.filter(s => s.raw_change > 0).length)
    const downCount = computed(() => sectors.value.filter(s => s.raw_change < 0).length)
    const flatCount = computed(() => sectors.value.filter(s => s.raw_change === 0).length)
    const total = computed(() => sectors.value.length || 1)
    
    const upPercent = computed(() => (upCount.value / total.value) * 100)
    const downPercent = computed(() => (downCount.value / total.value) * 100)
    const flatPercent = computed(() => (flatCount.value / total.value) * 100)
    
    const getFlowClass = (flow) => {
      if (!flow) return ''
      if (flow.startsWith('-')) return 'outflow'
      return 'inflow'
    }

    const openSectorModal = (sector = null) => {
      selectedSector.value = sector
      modalVisible.value = true
    }

    const closeSectorModal = () => {
      modalVisible.value = false
      selectedSector.value = null
    }

    watch([keyword, sortBy, changeFilter, flowFilter], () => {
      currentPage.value = 1
    })

    watch(totalPages, (pages) => {
      if (currentPage.value > pages) currentPage.value = pages
    })
    
    onMounted(() => {
      fetchSectors()
      if (props.autoRefresh) {
        refreshTimer = setInterval(fetchSectors, props.refreshInterval)
      }
    })
    
    onUnmounted(() => {
      if (refreshTimer) {
        clearInterval(refreshTimer)
      }
    })
    
    return {
      sectors,
      loading,
      error,
      updateTime,
      dataDate,
      isStale,
      isPartial,
      isFromCache,
      keyword,
      sortBy,
      changeFilter,
      flowFilter,
      modalVisible,
      selectedSector,
      pageSize,
      currentPage,
      totalPages,
      pageStart,
      filteredSectors,
      displayedSectors,
      upCount,
      downCount,
      flatCount,
      upPercent,
      downPercent,
      flatPercent,
      fetchSectors,
      getFlowClass,
      openSectorModal,
      closeSectorModal
    }
  }
}
</script>

<style scoped>
.sector-rank-container {
  background: var(--glass-bg-card);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 16px;
  box-shadow: var(--shadow-glass);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--glass-border-subtle);
}

.section-header h3 {
  flex-shrink: 0;
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}

.filter-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}

.filter-row {
  display: flex;
  gap: 6px;
  align-items: center;
}

.sort-select {
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-pill);
  font-size: 11.5px;
  background: var(--glass-bg-subtle);
  color: var(--text-secondary);
  cursor: pointer;
}

.market-stats {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.stat-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  padding: 2px 9px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.stat-chip.total { color: var(--accent-primary); background: var(--accent-primary-soft); }
.stat-chip.up { color: var(--up-color); background: var(--up-bg); }
.stat-chip.flat { color: var(--text-secondary); background: var(--glass-bg-subtle); }
.stat-chip.down { color: var(--down-color); background: var(--down-bg); }
.stat-chip.page { color: var(--accent-violet); background: var(--accent-violet-soft); }

.search-input {
  min-width: 0;
  height: 30px;
  padding: 0 12px;
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-pill);
  background: var(--glass-bg-input);
  color: var(--text-primary);
  font-size: 12px;
  outline: none;
  transition: all 0.2s;
}

.search-input:focus {
  border-color: var(--accent-primary-border);
  background: var(--glass-bg-card-strong);
  box-shadow: 0 0 0 3px var(--accent-primary-soft);
}

.header-search {
  flex: 1;
  max-width: 400px;
}

.refresh-btn,
.expand-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 13px;
  border-radius: var(--radius-pill);
  transition: all 0.2s;
  flex-shrink: 0;
}

.refresh-btn:hover:not(:disabled),
.expand-btn:hover:not(:disabled) {
  background: var(--glass-bg-hover);
  border-color: var(--glass-border-strong);
  color: var(--text-primary);
}

.refresh-btn:disabled,
.expand-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.spinning {
  display: inline-block;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* 涨跌分布�?*/
.overview-bar {
  display: flex;
  height: 24px;
  border-radius: var(--radius-pill);
  overflow: hidden;
  margin-bottom: 12px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
}

.bar-section {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 600;
  color: #fff;
  transition: width 0.3s ease;
  font-variant-numeric: tabular-nums;
}

.bar-section.up { background: var(--up-color); }
.bar-section.flat { background: var(--flat-color); }
.bar-section.down { background: var(--down-color); }

/* 板块列表 */
.sector-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: none;
  overflow: visible;
  padding-right: 4px;
}

.sector-item {
  display: flex;
  align-items: center;
  padding: 9px 12px;
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-md);
  transition: all 0.18s ease;
  border-left: 3px solid transparent;
  cursor: pointer;
}

.sector-item:hover {
  background: var(--glass-bg-hover);
  border-color: var(--glass-border-strong);
}

.sector-item.up {
  border-left-color: var(--up-color);
  background: var(--up-bg);
}

.sector-item.down {
  border-left-color: var(--down-color);
  background: var(--down-bg);
}

.sector-rank {
  width: 26px;
  height: 26px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--glass-bg-card);
  border: 1px solid var(--glass-border-subtle);
  border-radius: 50%;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--text-secondary);
  margin-right: 10px;
  font-variant-numeric: tabular-nums;
}

.sector-item:nth-child(1) .sector-rank { background: linear-gradient(135deg, #f6c95c, #e59624); border-color: transparent; color: #fff; }
.sector-item:nth-child(2) .sector-rank { background: linear-gradient(135deg, #c2ccd8, #94a3b8); border-color: transparent; color: #fff; }
.sector-item:nth-child(3) .sector-rank { background: linear-gradient(135deg, #e0a672, #b87333); border-color: transparent; color: #fff; }

.sector-info { flex: 1; min-width: 0; }
.sector-name { font-size: 13px; font-weight: 600; color: var(--text-primary); margin-bottom: 1px; }
.sector-flow { font-size: 11px; color: var(--text-tertiary); font-variant-numeric: tabular-nums; }
.sector-flow .label { margin-right: 4px; }
.sector-flow .inflow { color: var(--up-color); font-weight: 600; }
.sector-flow .outflow { color: var(--down-color); font-weight: 600; }
.sector-flow .pct { margin-left: 4px; color: var(--text-tertiary); }

.sector-change {
  font-size: 14px;
  font-weight: 700;
  min-width: 64px;
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.sector-change.up { color: var(--up-color); }
.sector-change.down { color: var(--down-color); }

.empty-filter {
  margin-top: 12px;
  padding: 24px 12px;
  border: 1px dashed var(--glass-border-subtle);
  border-radius: var(--radius-md);
  text-align: center;
  color: var(--text-tertiary);
  font-size: 12.5px;
  background: var(--glass-bg-subtle);
}

.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--glass-border-subtle);
}

.page-btn {
  min-width: 60px;
  height: 28px;
  padding: 0 12px;
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-pill);
  background: var(--glass-bg-subtle);
  color: var(--text-primary);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.18s;
}

.page-btn:hover:not(:disabled) {
  border-color: var(--glass-border-strong);
  background: var(--glass-bg-hover);
  color: var(--accent-primary);
}

.page-btn:disabled { cursor: not-allowed; opacity: 0.4; }
.page-info { min-width: 80px; text-align: center; color: var(--text-secondary); font-size: 11.5px; font-weight: 600; font-variant-numeric: tabular-nums; }

/* 状�?*/
.loading-state,
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
  color: var(--text-secondary, #999);
}

.loading-spinner {
  width: 24px;
  height: 24px;
  border: 2px solid var(--border-color, #eee);
  border-top-color: var(--primary-color, #81D8CF);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
  margin-bottom: 8px;
}

.error-state button {
  margin-top: 12px;
  padding: 6px 16px;
  background: var(--primary-color, #81D8CF);
  color: #fff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
}

.update-time {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--text-tertiary, #bbb);
}

.data-source-badge {
  padding: 1px 8px;
  border-radius: 4px;
  font-weight: 600;
  font-size: 11px;
  background: #fef3c7;
  color: #d97706;
}

.data-source-badge.stale {
  background: #e0e7ff;
  color: #4f46e5;
}

.data-date {
  color: #8b5cf6;
  background: #f3efff;
  padding: 1px 6px;
  border-radius: 4px;
}

.last-refresh {
  color: var(--text-tertiary, #bbb);
}

.sector-modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 3000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px;
  background: var(--glass-bg-overlay);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.sector-modal {
  width: min(920px, 94vw);
  height: min(760px, 88vh);
  display: flex;
  flex-direction: column;
  padding: 22px;
  border-radius: var(--radius-xl);
  background: var(--glass-bg-card-strong);
  backdrop-filter: var(--glass-blur-lg);
  -webkit-backdrop-filter: var(--glass-blur-lg);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}

.modal-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--glass-border-subtle);
}

.modal-header h3 {
  margin: 0 0 6px;
  font-size: 19px;
  color: var(--text-primary);
}

.modal-header p {
  margin: 0;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.modal-close {
  width: 32px;
  height: 32px;
  border: 1px solid var(--glass-border-subtle);
  border-radius: var(--radius-pill);
  background: var(--glass-bg-subtle);
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 20px;
  line-height: 1;
}

.modal-close:hover {
  background: var(--glass-bg-hover);
  color: var(--text-primary);
}

.modal-overview { flex-shrink: 0; margin: 16px 0; }

.modal-sector-list {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  overflow-y: auto;
  padding-right: 6px;
}

.modal-sector-item {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 62px;
  padding: 12px;
  border: 1px solid var(--glass-border-subtle);
  border-left: 4px solid transparent;
  border-radius: var(--radius-md);
  background: var(--glass-bg-subtle);
}

.modal-sector-item.up { border-left-color: var(--up-color); background: var(--up-bg); }
.modal-sector-item.down { border-left-color: var(--down-color); background: var(--down-bg); }
.modal-sector-item.selected { border-color: var(--accent-primary); box-shadow: 0 0 0 3px var(--accent-primary-soft); }

.modal-rank {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--glass-bg-card);
  color: var(--text-secondary);
  font-weight: 700;
}

.modal-sector-main { min-width: 0; flex: 1; }
.modal-sector-name { margin-bottom: 4px; color: var(--text-primary); font-size: 14.5px; font-weight: 700; }
.modal-sector-flow { color: var(--text-secondary); font-size: 12px; font-variant-numeric: tabular-nums; }
.modal-sector-flow .inflow { color: var(--up-color); font-weight: 700; }
.modal-sector-flow .outflow { color: var(--down-color); font-weight: 700; }
.modal-sector-change { min-width: 72px; text-align: right; font-size: 17px; font-weight: 800; font-variant-numeric: tabular-nums; }
.modal-sector-change.up { color: var(--up-color); }
.modal-sector-change.down { color: var(--down-color); }

@media (max-width: 1280px) {
  .section-header {
    gap: 8px;
  }

  .filter-row {
    flex-direction: column;
  }
}

@media (max-width: 768px) {
  .sector-modal-overlay {
    padding: 12px;
  }

  .sector-modal {
    width: 100%;
    height: 90vh;
    padding: 14px;
  }

  .modal-sector-list {
    grid-template-columns: 1fr;
  }

  .section-header {
    align-items: center;
  }

  .header-search {
    max-width: none;
  }

  .filter-row {
    flex-direction: column;
  }
}
</style>
