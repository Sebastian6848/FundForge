<template>
  <div class="workspace">
    <div class="app-frame" :inert="watchlistDrawerOpen" :class="{ 'sidebar-collapsed': sidebarCollapsed }">
      <aside class="nav-sidebar" :class="{ collapsed: sidebarCollapsed }">
        <div class="sidebar-top">
          <div class="brand" @click="resetToDashboard" title="返回市场大盘">
            <div class="brand-mark" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 17l5-5 4 4 7-8" />
                <path d="M15 8h4v4" />
              </svg>
            </div>
            <span v-show="!sidebarCollapsed" class="brand-name">FundForge</span>
          </div>
          <button
            class="collapse-btn"
            @click="sidebarCollapsed = !sidebarCollapsed"
            :title="sidebarCollapsed ? '展开侧栏' : '收起侧栏'"
            aria-label="切换侧栏折叠"
          >
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <rect x="3" y="4" width="18" height="16" rx="2.5" />
              <path d="M9 4v16" />
            </svg>
          </button>
        </div>

        <nav class="sidebar-nav" aria-label="主导航">
          <div class="nav-group">
            <span v-show="!sidebarCollapsed" class="nav-group-label">资产管理</span>
            <button class="nav-item" :class="{ active: viewMode === 'assets' }" @click="navigateToMode('assets')" title="资产账本">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">
                <path d="M20 8V4H6a3 3 0 0 0 0 6h15v10H6a3 3 0 0 1-3-3V7M21 14h-5v3h5"/>
              </svg>
              <span v-show="!sidebarCollapsed">资产账本</span>
            </button>
          </div>

          <div class="nav-group">
            <span v-show="!sidebarCollapsed" class="nav-group-label">市场研究</span>
            <button
              class="nav-item"
              :class="{ active: viewMode === 'dashboard' }"
              @click="resetToDashboard"
              title="市场大盘"
            >
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <rect x="3" y="3" width="7" height="7" rx="1.5" />
                <rect x="14" y="3" width="7" height="7" rx="1.5" />
                <rect x="14" y="14" width="7" height="7" rx="1.5" />
                <rect x="3" y="14" width="7" height="7" rx="1.5" />
              </svg>
              <span v-show="!sidebarCollapsed">市场大盘</span>
            </button>

            <button class="nav-item" :class="{ active: isStock }" @click="navigateToMode('stockList')" title="个股研究">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">
                <path d="M5 5v4m0 7v4m7-18v3m0 8v4m7-10v4m0 7v4"/>
                <rect x="3" y="9" width="4" height="7" rx="1"/><rect x="10" y="5" width="4" height="8" rx="1"/><rect x="17" y="11" width="4" height="7" rx="1"/>
              </svg>
              <span v-show="!sidebarCollapsed">个股研究</span>
            </button>
            <button class="nav-item" :class="{ active: viewMode === 'fundList' || viewMode === 'fund' }" @click="navigateToMode('fundList')" title="基金研究">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">
                <path d="M10 3a9 9 0 1 0 11 11H10Z M14 2v8h8a9 9 0 0 0-8-8Z"/>
              </svg>
              <span v-show="!sidebarCollapsed">基金研究</span>
            </button>
            <button
              class="nav-item"
              :class="{ active: viewMode === 'backtest' }"
              @click="navigateToMode('backtest')"
              title="定投回测"
            >
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
                <path d="M3 3v5h5" />
                <path d="M12 7v5l3 2" />
              </svg>
              <span v-show="!sidebarCollapsed">定投回测</span>
            </button>

            <button
              class="nav-item"
              :class="{ active: viewMode === 'research' }"
              @click="navigateToMode('research')"
              title="投研看板"
            >
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 3v18h18" />
                <path d="M7 15l4-4 3 3 5-6" />
              </svg>
              <span v-show="!sidebarCollapsed">投研看板</span>
            </button>
            <button
              class="nav-item"
              :class="{ active: compareMode }"
              @click="handleSidebarCompare"
              title="基金对比"
            >
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M18 20V10" />
                <path d="M12 20V4" />
                <path d="M6 20v-6" />
              </svg>
              <span v-show="!sidebarCollapsed">基金对比</span>
              <span v-if="!sidebarCollapsed && compareFunds.length" class="nav-count">{{ compareFunds.length }}</span>
            </button>
          </div>
          <div class="nav-group planned" v-for="item in future" :key="item.name">
            <button class="nav-item" disabled :title="item.name + ' · 筹备中'">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">
                <path :d="item.icon" />
              </svg>
              <span v-show="!sidebarCollapsed">{{ item.name }}</span>
              <small v-show="!sidebarCollapsed">筹备中</small>
            </button>
          </div>
        </nav>

        <div class="sidebar-footer">
          <button
            class="theme-toggle"
            @click="toggleTheme"
            :title="theme === 'dark' ? '切换为浅色主题' : '切换为深色主题'"
          >
            <span class="theme-icon" aria-hidden="true">
              <svg v-if="theme === 'dark'" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
              </svg>
              <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
              </svg>
            </span>
            <span v-show="!sidebarCollapsed" class="theme-label">
              {{ theme === 'dark' ? '深色模式' : '浅色模式' }}
            </span>
          </button>

          <div v-show="!sidebarCollapsed" class="data-status-row">
            <span class="status-dot"></span>
            <span class="tabular-nums">{{ currentTime }}</span>
          </div>
        </div>
      </aside>

      <div class="workspace-area">
        <header class="workspace-topbar">
          <div class="topbar-title-group">
            <button
              v-if="canGoBack"
              class="icon-btn"
              @click="goBack"
              title="返回上一步"
              aria-label="返回上一步"
            >
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M15 18l-6-6 6-6" />
              </svg>
            </button>
            <h1 class="page-heading">{{ pageTitle }}</h1>
          </div>

          <div class="topbar-search">
            <InstrumentSearch
              v-if="isStock || ['dashboard', 'assets', 'research'].includes(viewMode)"
              :key="viewMode"
              :include-funds="!isStock"
              @fund-selected="handleHeaderSearch"
            />
            <FundSearch v-else @fund-selected="handleHeaderSearch" :compact="true" />
          </div>

          <nav v-if="viewMode === 'stock'" class="stock-links" aria-label="个股研究分区">
            <button v-for="(label, key) in stockSections" :key="key" @click="goToSection(key)">{{ label }}</button>
          </nav>
          <div v-else-if="!isStock" class="topbar-actions">
            <button class="ui-btn ui-btn-primary" @click="handleSidebarCompare">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M12 5v14M5 12h14" />
              </svg>
              <span>{{ compareMode ? '退出对比' : '添加对比' }}</span>
            </button>
          </div>
        </header>

        <main class="workspace-main">
          <RouterView :key="viewMode === 'stock' ? route.path : undefined" />
        </main>

        <footer class="workspace-footer">
          <span v-if="isStock">行情及财务数据可能延迟，请以交易所和公司披露为准</span>
          <span v-else-if="viewMode === 'dashboard'">TradingView / Yahoo Finance / CNN / 百度股市通 / 集金号 · 行情可能延迟</span>
          <span v-else>数据来源：天天基金 / 东方财富 / 同花顺 / 百度股市通</span>
        </footer>
      </div>
    </div>

    <button
      ref="watchlistTrigger"
      class="watchlist-trigger"
      type="button"
      aria-label="打开我的自选"
      title="我的自选"
      aria-haspopup="dialog"
      :aria-expanded="watchlistDrawerOpen"
      :inert="watchlistDrawerOpen"
      @click="watchlistDrawerOpen = true"
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor"
        stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="m15 5-7 7 7 7" />
      </svg>
    </button>
    <Transition name="drawer-slide">
      <div v-if="watchlistDrawerOpen" class="drawer-overlay" @keydown.esc.stop="watchlistDrawerOpen = false" @click.self="watchlistDrawerOpen = false">
        <div class="drawer-panel" role="dialog" aria-modal="true" aria-labelledby="watchlist-title">
          <div class="drawer-header">
            <h3 id="watchlist-title">我的自选</h3>
            <button ref="drawerClose" class="icon-btn" @click="watchlistDrawerOpen = false" aria-label="关闭自选抽屉">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M18 6L6 18M6 6l12 12" />
              </svg>
            </button>
          </div>
          <div class="drawer-body">
            <FundWatchlist
              @view-fund="handleDrawerFundView"
              @add-to-compare="handleAddToCompare"
              :compareMode="compareMode"
              :compareFunds="compareFunds"
              :showCompareToggle="true"
              @toggle-compare="toggleCompareMode"
            />
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { fundCode, useWorkspace } from './workspace'
import FundSearch from '../features/funds/components/FundSearch.vue'
import InstrumentSearch from '../shared/components/InstrumentSearch.vue'
import FundWatchlist from '../features/watchlist/components/FundWatchlist.vue'

const future = [
  { name: 'Agent 投研助手', icon: 'M12 3v4M4 7h16v13H4zM9 11v4m6-4v4M1 12h3m16 0h3' },
  { name: '自动化监控', icon: 'M2 12h5l3-9 4 18 3-9h5' }
]
const stockSections = { quote: '行情', financials: '财报', profile: '档案', dividends: '分红' }
const goToSection = key => document.getElementById('stock-panel-' + key)?.scrollIntoView()
const router = useRouter()
const route = useRoute()
const store = useWorkspace()
const { compareFunds, watchlistDrawerOpen } = storeToRefs(store)
const { handleAddToCompare, handleSidebarCompare, toggleCompareMode } = store
const handleHeaderSearch = store.openFund
const watchlistTrigger = ref(null)
const drawerClose = ref(null)
watch(watchlistDrawerOpen, open => {
  const target = open ? drawerClose : watchlistTrigger
  target.value?.focus({ preventScroll: true })
}, { flush: 'post' })

function handleDrawerFundView(selection) {
  if (route.name !== 'backtest') return store.openFund(selection)
  const code = fundCode(selection)
  if (!code) return
  watchlistDrawerOpen.value = false
  router.push({ name: 'backtest', params: { code } })
}
const viewMode = computed(() => route.name)
const isStock = computed(() => ['stock', 'stockList'].includes(viewMode.value))
const pageTitle = computed(() => String(route.meta.title || '市场大盘'))
const compareMode = computed(() => route.name === 'compare')
const canGoBack = computed(() => Boolean(route.fullPath && window.history.state?.back))
const goBack = () => router.back()
const navigateToMode = name => {
  watchlistDrawerOpen.value = false
  router.push({ name, params: name === 'backtest' && !isStock.value ? { code: route.params.code } : {} })
}
const resetToDashboard = () => navigateToMode('dashboard')
const sidebarCollapsed = ref(false)
function revealActive() {
  if (window.matchMedia('(max-width: 900px)').matches) {
    document.querySelector('.sidebar-nav .active')?.scrollIntoView({ block: 'nearest', inline: 'center' })
  }
}
watch(viewMode, revealActive, { flush: 'post' })
const theme = ref(document.documentElement.getAttribute('data-theme') || 'light')
const currentTime = ref('')
const toggleTheme = () => {
  const next = theme.value === 'dark' ? 'light' : 'dark'
  theme.value = next
  document.documentElement.setAttribute('data-theme', next)
  try {
    localStorage.setItem('fundforge-theme', next)
  } catch (e) {
    // ignore storage errors
  }
}
const updateTime = () => {
  const now = new Date()
  currentTime.value = now.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

let clock
onMounted(() => {
  revealActive()
  updateTime()
  clock = setInterval(updateTime, 60000)
})
onUnmounted(() => clearInterval(clock))
</script>

<style src="./workspace.css"></style>
