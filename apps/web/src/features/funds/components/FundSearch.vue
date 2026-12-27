<template>
  <div class="fund-search" :class="{ 'compact-mode': compact }">
    <div class="search-box">
      <span class="search-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="11" cy="11" r="7" />
          <path d="M21 21l-4.3-4.3" />
        </svg>
      </span>
      <input
        v-model="searchKeyword"
        @input="handleSearch"
        @keyup.enter="performSearch"
        :placeholder="compact ? '搜索基金名称、拼音或代码' : '输入基金代码或名称搜索…'"
        class="search-input" aria-label="搜索基金"
      />
      <button type="button" @click="performSearch" class="search-btn">搜索</button>
      <button
        type="button"
        @click="updateDatabase"
        :disabled="updating"
        class="refresh-btn"
        :title="dbStatus.has_cache ? `${dbStatus.count}只基金 | 更新: ${formatDate(dbStatus.last_update)}` : '更新基金数据库'"
        aria-label="更新基金数据库"
      >
        <span v-if="updating" class="spinner"></span>
        <svg v-else viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 12a9 9 0 1 1-2.64-6.36" />
          <path d="M21 3v6h-6" />
        </svg>
      </button>
    </div>

    <div v-if="searchResults.length > 0" class="search-results">
      <div
        v-for="fund in searchResults"
        :key="fund.CODE"
        class="search-item"
        @click="selectFund(fund)"
      >
        <span class="search-code tabular-nums">{{ fund.CODE }}</span>
        <span class="search-name">{{ fund.NAME }}</span>
        <span class="search-type">{{ fund.TYPE || '基金' }}</span>
      </div>
    </div>

    <div v-if="loading" class="loading">搜索中…</div>
  </div>
</template>

<script>
import { fundAPI } from '../api'

export default {
  name: 'FundSearch',
  props: {
    compact: {
      type: Boolean,
      default: false
    }
  },
  emits: ['fund-selected'],
  data() {
    return {
      searchKeyword: '',
      searchResults: [],
      loading: false,
      updating: false,
      searchTimer: null,
      dbStatus: {
        count: 0,
        last_update: '',
        has_cache: false
      }
    }
  },
  mounted() {
    this.fetchDbStatus()
  },
  methods: {
    async fetchDbStatus() {
      try {
        const response = await fundAPI.getSearchStatus()
        this.dbStatus = response.data
      } catch (error) {
        console.error('获取数据库状态失败:', error)
      }
    },

    async updateDatabase() {
      if (this.updating) return

      this.updating = true
      try {
        const response = await fundAPI.updateSearchDatabase()
        if (response.data.success) {
          this.dbStatus = {
            count: response.data.count,
            last_update: response.data.last_update,
            has_cache: true
          }
          alert(`更新成功，已加载 ${response.data.count} 只基金`)
        } else {
          alert(`更新失败: ${response.data.error}`)
        }
      } catch (error) {
        console.error('更新数据库失败:', error)
        alert('更新失败，请检查网络连接')
      } finally {
        this.updating = false
      }
    },

    formatDate(dateStr) {
      if (!dateStr) return '未知'
      return dateStr.split(' ')[0]
    },

    handleSearch() {
      clearTimeout(this.searchTimer)
      if (this.searchKeyword.length >= 1) {
        this.searchTimer = setTimeout(this.performSearch, 150)
      } else {
        this.searchResults = []
      }
    },

    async performSearch() {
      if (!this.searchKeyword.trim()) return

      this.loading = true
      try {
        const response = await fundAPI.searchFunds(this.searchKeyword)
        this.searchResults = response.data.data || []
      } catch (error) {
        console.error('搜索失败:', error)
        this.searchResults = []
      } finally {
        this.loading = false
      }
    },

    selectFund(fund) {
      this.$emit('fund-selected', fund)
      this.searchResults = []
      this.searchKeyword = ''
    }
  }
}
</script>

<style scoped src="../../../shared/components/instrument-search.css"></style>
<style scoped>
.fund-search {
  position: relative;
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  padding: 12px 14px;
  box-shadow: var(--shadow-card);
  margin-bottom: 14px;
}

.fund-search.compact-mode {
  margin-bottom: 0;
  background: transparent;
  border: none;
  padding: 0;
  box-shadow: none;
}

.search-input {
  padding-right: 38px;
}

.refresh-btn {
  position: absolute;
  right: 68px;
  width: 28px;
  height: 28px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  border-radius: var(--radius-md);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.refresh-btn:hover:not(:disabled) {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.refresh-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid var(--border-default);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.75s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.loading {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  z-index: 1000;
  text-align: center;
  padding: 10px;
  color: var(--text-secondary);
  font-size: 12.5px;
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-popover);
}
</style>
