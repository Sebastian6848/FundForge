<template>
  <UiCard
    title="同类型基金涨幅榜"
    :expandable="expandable"
    :expanded="isExpanded"
    @expand="$emit('expand')"
  >
    <template #actions>
      <SegmentedControl
        v-model="activeKey"
        :items="periodItems"
        aria-label="榜单主题切换"
        size="xs"
      />
    </template>

    <div v-if="currentFunds.length > 0" class="fund-grid">
      <button
        v-for="(fund, index) in currentFunds"
        :key="fund.code"
        type="button"
        class="fund-item"
        @click="$emit('fund-select', fund.code)"
      >
        <span class="rank tabular-nums" :class="{ 'is-top': index < 3 }">{{ index + 1 }}</span>
        <span class="fund-info">
          <span class="fund-name" :title="fund.name">{{ fund.name }}</span>
          <span class="fund-code tabular-nums">{{ fund.code }}</span>
        </span>
        <span class="return-rate tabular-nums" :class="getReturnClass(fund.return_rate)">
          {{ formatReturn(fund.return_rate) }}
        </span>
      </button>
    </div>
    <div v-else class="empty-wrap">暂无数据</div>
  </UiCard>
</template>

<script>
import { ref, computed } from 'vue'
import UiCard from '../../../../shared/components/UiCard.vue'
import SegmentedControl from '../../../../shared/components/SegmentedControl.vue'

export default {
  name: 'FundSameType',
  components: { UiCard, SegmentedControl },
  props: {
    sameTypeFunds: { type: Array, default: () => [] },
    expandable: { type: Boolean, default: false },
    isExpanded: { type: Boolean, default: false }
  },
  emits: ['fund-select', 'expand'],
  setup(props) {
    const activeKey = ref('0')
    const periodItems = [
      { value: '0', label: '主题1' },
      { value: '1', label: '主题2' },
      { value: '2', label: '主题3' },
      { value: '3', label: '主题4' },
      { value: '4', label: '主题5' }
    ]

    const currentFunds = computed(() => {
      if (!Array.isArray(props.sameTypeFunds)) return []
      return props.sameTypeFunds[Number(activeKey.value)] || []
    })

    const getReturnClass = (rate) => {
      const value = parseFloat(rate)
      if (!Number.isFinite(value) || value === 0) return ''
      return value > 0 ? 'ui-text-up' : 'ui-text-down'
    }

    const formatReturn = (rate) => {
      const value = parseFloat(rate)
      if (isNaN(value)) return '--'
      return `${value > 0 ? '+' : ''}${value.toFixed(2)}%`
    }

    return {
      activeKey,
      periodItems,
      currentFunds,
      getReturnClass,
      formatReturn
    }
  }
}
</script>

<style scoped>
.fund-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 10px;
  overflow-y: auto;
  align-content: start;
}

.fund-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
  cursor: pointer;
  text-align: left;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}

.fund-item:hover {
  background: var(--bg-hover);
  border-color: var(--border-strong);
}

.rank {
  width: 22px;
  height: 22px;
  border-radius: var(--radius-sm);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-tertiary);
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  flex-shrink: 0;
}

.rank.is-top {
  color: var(--accent);
  background: var(--accent-soft);
  border-color: var(--accent-border);
}

.fund-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.fund-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.fund-code {
  font-size: 11px;
  color: var(--text-tertiary);
}

.return-rate {
  font-size: 13.5px;
  font-weight: 700;
  flex-shrink: 0;
}

.empty-wrap {
  padding: 36px 0;
  text-align: center;
  color: var(--text-tertiary);
  font-size: 13px;
}
</style>
