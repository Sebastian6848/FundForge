<template>
  <div class="fund-search" :class="{ 'compact-mode': compact }">
    <div class="search-header">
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
          :placeholder="compact ? '搜索基金代码、名称或拼音...' : '输入基金代码或名称搜索...'"
          class="search-input"
        />
        <button @click="performSearch" class="search-btn">搜索</button>
        <button 
          @click="updateDatabase" 
          :disabled="updating"
          class="refresh-btn"
          :title="dbStatus.has_cache ? `${dbStatus.count}只基金 | 更新: ${formatDate(dbStatus.last_update)}` : '更新基金数据库'"
        >
          <span v-if="updating" class="spinner"></span>
          <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 12a9 9 0 1 1-2.64-6.36" />
            <path d="M21 3v6h-6" />
          </svg>
        </button>
      </div>
    </div>
    
    <div v-if="searchResults.length > 0" class="search-results">
      <div
        v-for="fund in searchResults"
        :key="fund.CODE"
        class="fund-item"
        @click="selectFund(fund)"
      >
        <div class="fund-code">{{ fund.CODE }}</div>
        <div class="fund-name">{{ fund.NAME }}</div>
        <div class="fund-type">{{ fund.TYPE || '基金' }}</div>
      </div>
    </div>
    
    <div v-if="loading" class="loading">搜索中...</div>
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
          alert(`✅ 更新成功！已加载 ${response.data.count} 只基金`)
        } else {
          alert(`❌ 更新失败: ${response.data.error}`)
        }
      } catch (error) {
        console.error('更新数据库失败:', error)
        alert('❌ 更新失败，请检查网络连接')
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
  margin-bottom: 16px;
  background: var(--glass-bg-card);
  backdrop-filter: var(--glass-blur);
  -webkit-backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 14px 16px;
  box-shadow: var(--shadow-glass);
  position: relative;
}

.fund-search.compact-mode {
  margin-bottom: 0;
  background: transparent;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
  border: none;
  padding: 0;
  box-shadow: none;
}

.fund-search.compact-mode .search-results {
  position: absolute;
  top: calc(100% + 8px);
  left: 0;
  right: 0;
  z-index: 1000;
  margin-top: 0;
}

.fund-search.compact-mode .loading {
  position: absolute;
  top: calc(100% + 8px);
  left: 0;
  right: 0;
  z-index: 1000;
  margin-top: 0;
  background: var(--glass-bg-card-strong);
  backdrop-filter: var(--glass-blur-lg);
  -webkit-backdrop-filter: var(--glass-blur-lg);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-lg);
}

.search-header {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.search-box {
  position: relative;
  display: flex;
  gap: 6px;
  flex: 1;
  min-width: 200px;
  align-items: center;
}

.search-icon {
  position: absolute;
  left: 14px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-tertiary);
  display: flex;
  align-items: center;
  pointer-events: none;
  z-index: 1;
}

.search-input {
  flex: 1;
  height: 36px;
  padding: 0 14px 0 38px;
  border: 1px solid var(--lg-field-outline);
  border-radius: var(--radius-pill);
  background-color: var(--lg-field-glass);
  color: var(--text-primary);
  font-size: 13px;
  transition: background-color 0.2s ease, box-shadow 0.2s ease;
  min-width: 140px;
}

.search-input::placeholder {
  color: var(--text-tertiary);
}

.search-input:focus {
  outline: none;
  background-color: var(--glass-bg-card-strong);
  box-shadow: 0 0 0 3px var(--accent-primary-soft), var(--shadow-field);
}

.search-btn {
  height: 36px;
  padding: 0 16px;
  background: var(--accent-navy);
  color: var(--text-inverse);
  border: none;
  border-radius: var(--radius-pill);
  cursor: pointer;
  font-weight: 600;
  font-size: 12.5px;
  transition: transform 0.14s ease, background-color 0.2s ease, box-shadow 0.2s ease;
  box-shadow: var(--shadow-sm);
  white-space: nowrap;
}

.search-btn:hover {
  background: var(--accent-navy-hover);
  transform: translateY(-0.5px);
  box-shadow: var(--shadow-md);
}

.search-btn:active {
  transform: scale(0.96);
}

.refresh-btn {
  width: 36px;
  height: 36px;
  border: 1px solid var(--lg-field-outline);
  background-color: var(--lg-field-glass);
  color: var(--text-secondary);
  border-radius: var(--radius-pill);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.2s ease, color 0.2s ease, transform 0.28s ease;
  flex-shrink: 0;
}

.refresh-btn:hover:not(:disabled) {
  background: var(--glass-bg-hover);
  border-color: var(--glass-border-strong);
  color: var(--text-primary);
  transform: rotate(180deg);
}

.refresh-btn:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid var(--glass-border-subtle);
  border-top-color: var(--accent-primary);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.search-results {
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-md);
  max-height: 290px;
  overflow-y: auto;
  background: var(--glass-bg-card-strong);
  backdrop-filter: var(--glass-blur-lg);
  -webkit-backdrop-filter: var(--glass-blur-lg);
  box-shadow: var(--shadow-lg);
  margin-top: 10px;
  padding: 6px;
}

.fund-item {
  padding: 9px 12px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 10px;
  transition: background-color 0.16s ease;
}

.fund-item:hover {
  background: var(--glass-bg-hover);
}

.fund-code {
  font-weight: 600;
  color: var(--accent-primary);
  font-variant-numeric: tabular-nums;
  font-size: 12.5px;
  min-width: 58px;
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
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  padding: 2px 9px;
  border-radius: var(--radius-pill);
  white-space: nowrap;
}

.loading {
  text-align: center;
  padding: 12px;
  color: var(--text-secondary);
  font-size: 13px;
}
</style>
