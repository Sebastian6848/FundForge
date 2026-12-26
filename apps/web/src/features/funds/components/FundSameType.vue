<template>
  <div class="same-type-container">
    <div class="section-header">
      <h3>📈 同类型基金涨幅榜</h3>
      <div class="period-tabs">
        <button
          v-for="(period, index) in periods"
          :key="index"
          :class="['period-tab', { active: activePeriod === index }]"
          @click.stop="activePeriod = index"
        >
          {{ period }}
        </button>
      </div>
    </div>

    <div class="fund-list" v-if="currentFunds.length > 0">
      <div
        v-for="(fund, index) in currentFunds"
        :key="fund.code"
        class="fund-item"
        @click.stop="onFundClick(fund.code)"
      >
        <div class="rank" :class="getRankClass(index)">{{ index + 1 }}</div>
        <div class="fund-info">
          <div class="fund-name" :title="fund.name">{{ fund.name }}</div>
          <div class="fund-code">{{ fund.code }}</div>
        </div>
        <div class="return-rate" :class="getReturnClass(fund.return_rate)">
          {{ formatReturn(fund.return_rate) }}
        </div>
      </div>
    </div>

    <div v-else class="empty-state">
      <span>暂无数据</span>
    </div>
  </div>
</template>

<script>
import { ref, computed } from 'vue'

export default {
  name: 'FundSameType',
  props: {
    sameTypeFunds: {
      type: Array,
      default: () => []
    },
    isExpanded: {
      type: Boolean,
      default: false
    }
  },
  emits: ['fund-select'],
  setup(props, { emit }) {
    const activePeriod = ref(0)
    const periods = ['主题1', '主题2', '主题3', '主题4', '主题5']

    const currentFunds = computed(() => {
      if (!props.sameTypeFunds || !Array.isArray(props.sameTypeFunds)) {
        return []
      }
      return props.sameTypeFunds[activePeriod.value] || []
    })

    const getRankClass = (index) => {
      if (index === 0) return 'rank-1'
      if (index === 1) return 'rank-2'
      if (index === 2) return 'rank-3'
      return ''
    }

    const getReturnClass = (rate) => {
      const value = parseFloat(rate)
      return value >= 0 ? 'positive' : 'negative'
    }

    const formatReturn = (rate) => {
      const value = parseFloat(rate)
      if (isNaN(value)) return '--'
      const sign = value >= 0 ? '+' : ''
      return `${sign}${value.toFixed(2)}%`
    }

    const onFundClick = (code) => {
      emit('fund-select', code)
    }

    return {
      activePeriod,
      periods,
      currentFunds,
      getRankClass,
      getReturnClass,
      formatReturn,
      onFundClick
    }
  }
}
</script>

<style scoped>
.same-type-container {
  padding: 14px 16px;
  height: 100%;
  display: flex;
  flex-direction: column;
  --header-padding-right: v-bind(isExpanded ? '44px' : '0');
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--glass-border-subtle);
  flex-wrap: wrap;
  gap: 8px;
  padding-right: var(--header-padding-right, 0);
}

.section-header h3 { font-size: 14.5px; font-weight: 700; color: var(--text-primary); margin: 0; }
.period-tabs { display: flex; gap: 3px; background: var(--glass-bg-subtle); padding: 2px; border-radius: var(--radius-pill); border: 1px solid var(--glass-border-subtle); }

.period-tab {
  padding: 3px 8px;
  font-size: 11px;
  font-weight: 500;
  border: none;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.18s;
}

.period-tab:hover { color: var(--text-primary); background: var(--glass-bg-hover); }
.period-tab.active { background: var(--accent-navy); color: var(--text-inverse); font-weight: 600; }

.fund-list {
  flex: 1;
  overflow-y: auto;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 8px;
  align-content: start;
}

.fund-item {
  display: flex;
  align-items: center;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  cursor: pointer;
  transition: all 0.18s ease;
  margin-bottom: 0;
}

.fund-item:hover {
  background: var(--glass-bg-hover);
  border-color: var(--glass-border-strong);
  transform: translateY(-1px);
}

.rank {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  color: var(--text-secondary);
  background: var(--glass-bg-subtle);
  border: 1px solid var(--glass-border-subtle);
  margin-right: 10px;
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

.rank-1 { background: linear-gradient(135deg, #f6c95c, #e59624); border-color: transparent; color: #fff; }
.rank-2 { background: linear-gradient(135deg, #c2ccd8, #94a3b8); border-color: transparent; color: #fff; }
.rank-3 { background: linear-gradient(135deg, #e0a672, #b87333); border-color: transparent; color: #fff; }

.fund-info { flex: 1; min-width: 0; margin-right: 8px; }
.fund-name { font-size: 13px; font-weight: 600; color: var(--text-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fund-code { font-size: 11px; color: var(--text-tertiary); margin-top: 1px; font-variant-numeric: tabular-nums; }
.return-rate { font-size: 13.5px; font-weight: 700; flex-shrink: 0; font-variant-numeric: tabular-nums; }
.return-rate.positive { color: var(--up-color); }
.return-rate.negative { color: var(--down-color); }
.empty-state { flex: 1; display: flex; align-items: center; justify-content: center; color: var(--text-tertiary); font-size: 13px; }
</style>
