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
        :placeholder="compact ? '搜索基金代码、名称或拼音…' : '输入基金代码或名称搜索…'"
        class="search-input"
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
        class="fund-item"
        @click="selectFund(fund)"
      >
        <span class="fund-code tabular-nums">{{ fund.CODE }}</span>
        <span class="fund-name">{{ fund.NAME }}</span>
        <span class="fund-type">{{ fund.TYPE || '基金' }}</span>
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

.search-box {
  position: relative;
  display: flex;
  gap: 6px;
  align-items: center;
}

.search-icon {
  position: absolute;
  left: 11px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-tertiary);
  display: flex;
  align-items: center;
  pointer-events: none;
}

.search-input {
  flex: 1;
  min-width: 120px;
  height: 34px;
  padding: 0 12px 0 34px;
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  background: var(--bg-subtle);
  color: var(--text-primary);
  font-size: 13px;
  transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;
}

.search-input:focus {
  outline: none;
  background: var(--bg-surface);
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.search-btn {
  height: 34px;
  padding: 0 14px;
  background: var(--accent);
  color: var(--text-inverse);
  border: none;
  border-radius: var(--radius-md);
  cursor: pointer;
  font-weight: 600;
  font-size: 12.5px;
  white-space: nowrap;
  transition: background-color 0.15s ease;
}

.search-btn:hover {
  background: var(--accent-hover);
}

.refresh-btn {
  width: 34px;
  height: 34px;
  border: 1px solid var(--border-default);
  background: var(--bg-surface);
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

.search-results {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  z-index: 1000;
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  max-height: 280px;
  overflow-y: auto;
  background: var(--bg-surface);
  box-shadow: var(--shadow-popover);
  padding: 4px;
}

.fund-item {
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 10px;
  transition: background-color 0.12s ease;
}

.fund-item:hover {
  background: var(--bg-hover);
}

.fund-code {
  font-weight: 600;
  color: var(--accent);
  font-size: 12.5px;
  min-width: 56px;
}

.fund-name {
  flex: 1;
  color: var(--text-primary);
  font-size: 13px;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fund-type {
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary);
  background: var(--bg-muted);
  padding: 2px 7px;
  border-radius: var(--radius-sm);
  white-space: nowrap;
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
