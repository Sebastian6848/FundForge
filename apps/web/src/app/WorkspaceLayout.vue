<template>
  <div class="workspace">
    <!-- 流动极光动态背景（在所有玻璃层之下缓慢漂移，标记为 Glisse backdrop） -->
    <div class="aurora-bg" data-glisse-backdrop="" aria-hidden="true">
      <span class="aurora-orb aurora-orb-1"></span>
      <span class="aurora-orb aurora-orb-2"></span>
      <span class="aurora-orb aurora-orb-3"></span>
      <span class="aurora-orb aurora-orb-4"></span>
    </div>

    <div class="app-frame" :class="{ 'sidebar-collapsed': sidebarCollapsed }">
      <!-- ==================== 左侧磨砂导航栏（对标参考图 healthy） ==================== -->
      <aside class="nav-sidebar" :class="{ collapsed: sidebarCollapsed }">
        <div class="sidebar-top">
          <div class="brand" @click="resetToDashboard" title="返回市场大盘">
            <div class="brand-mark" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 17l5-5 4 4 7-8" />
                <path d="M15 8h4v4" />
              </svg>
            </div>
            <span v-show="!sidebarCollapsed" class="brand-name">GoFundBot</span>
          </div>
          <button
            class="collapse-btn"
            @click="sidebarCollapsed = !sidebarCollapsed"
            :title="sidebarCollapsed ? '展开侧栏' : '收起侧栏'"
            aria-label="切换侧栏折叠"
          >
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <rect x="3" y="4" width="18" height="16" rx="3" />
              <path d="M9 4v16" />
            </svg>
          </button>
        </div>

        <nav class="sidebar-nav" aria-label="主导航">
          <div class="nav-group">
            <span v-show="!sidebarCollapsed" class="nav-group-label">工作台</span>
            <button
              class="nav-item"
              :class="{ active: viewMode === 'dashboard' }"
              @click="resetToDashboard"
              title="市场大盘"
            >
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 10.5L12 3l9 7.5" />
                <path d="M5 9.5V19a1 1 0 0 0 1 1h4v-5h4v5h4a1 1 0 0 0 1-1V9.5" />
              </svg>
              <span v-show="!sidebarCollapsed">市场大盘</span>
            </button>

            <button
              class="nav-item"
              :class="{ active: viewMode === 'portfolio' }"
              @click="navigateToMode('portfolio')"
              title="估值与持仓"
            >
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21.21 15.89A10 10 0 1 1 8 2.83" />
                <path d="M22 12A10 10 0 0 0 12 2v10z" />
              </svg>
              <span v-show="!sidebarCollapsed">估值与持仓</span>
            </button>
          </div>

          <div class="nav-group">
            <span v-show="!sidebarCollapsed" class="nav-group-label">研究工具</span>
            <button
              class="nav-item"
              :class="{ active: viewMode === 'screening' }"
              @click="navigateToMode('screening')"
              title="基金筛选"
            >
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3" />
              </svg>
              <span v-show="!sidebarCollapsed">基金筛选</span>
            </button>

            <button
              class="nav-item"
              :class="{ active: viewMode === 'backtest' }"
              @click="navigateToMode('backtest')"
              title="定投回测"
            >
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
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
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 3v18h18" />
                <path d="M7 15l4-4 3 3 5-6" />
              </svg>
              <span v-show="!sidebarCollapsed">投研看板</span>
            </button>
          </div>

          <div class="nav-group">
            <span v-show="!sidebarCollapsed" class="nav-group-label">快捷</span>
            <button
              class="nav-item"
              :class="{ active: watchlistDrawerOpen }"
              @click="watchlistDrawerOpen = !watchlistDrawerOpen"
              title="我的自选"
            >
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
              </svg>
              <span v-show="!sidebarCollapsed">我的自选</span>
            </button>

            <button
              class="nav-item"
              :class="{ active: compareMode }"
              @click="handleSidebarCompare"
              title="基金对比"
            >
              <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">
                <path d="M18 20V10" />
                <path d="M12 20V4" />
                <path d="M6 20v-6" />
              </svg>
              <span v-show="!sidebarCollapsed">基金对比</span>
              <span v-if="!sidebarCollapsed && compareFunds.length" class="nav-pill-count">{{ compareFunds.length }}</span>
            </button>
          </div>
        </nav>

        <!-- 侧栏底部：主题切换 + 状态指示 -->
        <div class="sidebar-footer">
          <button
            class="theme-card"
            @click="toggleTheme"
            :title="theme === 'dark' ? '切换为柔雾浅色主题' : '切换为烟熏暗夜主题'"
          >
            <span class="theme-avatar" aria-hidden="true">
              <svg v-if="theme === 'dark'" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
              </svg>
              <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
              </svg>
            </span>
            <span v-show="!sidebarCollapsed" class="theme-meta">
              <strong>{{ theme === 'dark' ? '极光翡翠暗夜' : '云雾淡蓝玻璃' }}</strong>
              <small>点击切换外观</small>
            </span>
          </button>

          <div v-show="!sidebarCollapsed" class="data-status-row">
            <span class="status-dot"></span>
            <span class="tabular-nums">{{ currentTime }}</span>
          </div>
        </div>
      </aside>

      <!-- ==================== 右侧主工作区 ==================== -->
      <div class="workspace-area">
        <!-- 轻盈顶部工具条（无厚重背景色条） -->
        <header class="workspace-topbar">
          <div class="topbar-title-group">
            <button
              v-if="canGoBack"
              class="icon-pill-btn"
              @click="goBack"
              title="返回上一步"
            >
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M15 18l-6-6 6-6" />
              </svg>
            </button>
            <h1 class="page-heading">{{ pageTitle }}</h1>
          </div>

          <div class="topbar-search">
            <FundSearch @fund-selected="handleHeaderSearch" :compact="true" />
          </div>

          <div class="topbar-actions">
            <button
              class="action-pill-ghost"
              @click="watchlistDrawerOpen = !watchlistDrawerOpen"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
              </svg>
              <span>自选</span>
            </button>
            <button
              class="action-pill-primary"
              @click="handleSidebarCompare"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M18 20V10M12 20V4M6 20v-6" />
              </svg>
              <span>{{ compareMode ? '退出对比' : '基金对比' }}</span>
            </button>
          </div>
        </header>

        <main class="workspace-main">
          <RouterView />
        </main>

        <footer class="workspace-footer">
          <span>数据来源：天天基金 / 东方财富 / 百度股市通</span>
        </footer>
      </div>
    </div>

    <!-- 全局可呼出自选抽屉（基金详情页也能一键快速切基金/加对比） -->
    <Transition name="drawer-slide">
      <div v-if="watchlistDrawerOpen" class="drawer-overlay" @click.self="watchlistDrawerOpen = false">
        <div class="drawer-panel">
          <div class="drawer-header">
            <h3>我的自选</h3>
            <button class="icon-pill-btn" @click="watchlistDrawerOpen = false" aria-label="关闭自选抽屉">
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
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useWorkspace } from './workspace'
import FundSearch from '../features/funds/components/FundSearch.vue'
import FundWatchlist from '../features/watchlist/components/FundWatchlist.vue'

const router = useRouter()
const route = useRoute()
const store = useWorkspace()
const { compareFunds, watchlistDrawerOpen } = storeToRefs(store)
const { handleAddToCompare, handleSidebarCompare, toggleCompareMode } = store
const handleHeaderSearch = store.openFund
const handleDrawerFundView = store.openFund
const viewMode = computed(() => route.name)
const pageTitle = computed(() => String(route.meta.title || '市场大盘'))
const compareMode = computed(() => route.name === 'compare')
const canGoBack = computed(() => Boolean(route.fullPath && window.history.state?.back))
const goBack = () => router.back()
const navigateToMode = name => {
  watchlistDrawerOpen.value = false
  router.push({ name, params: name === 'backtest' ? { code: route.params.code } : {} })
}
const resetToDashboard = () => navigateToMode('dashboard')
const sidebarCollapsed = ref(false)
const theme = ref(document.documentElement.getAttribute('data-theme') || 'light')
const currentTime = ref('')
const toggleTheme = () => {
  const next = theme.value === 'dark' ? 'light' : 'dark'
  theme.value = next
  document.documentElement.setAttribute('data-theme', next)
  try {
    localStorage.setItem('gofundbot-theme', next)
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
  updateTime()
  clock = setInterval(updateTime, 60000)
})
onUnmounted(() => clearInterval(clock))
</script>

<style src="./workspace.css"></style>
