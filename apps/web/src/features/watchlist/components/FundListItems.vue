<template>
  <div class="fund-list-items" @dragover.prevent @drop="$emit('drop', $event, groupId)">
    <div
      v-for="(fund, index) in funds"
      :key="fund.fund_code"
      class="list-item"
      :class="{ 
        'selected': selectedFunds.includes(fund.fund_code),
        'dragging': isDragging(index)
      }"
      :draggable="editMode"
      @dragstart="$emit('drag-start', $event, index, groupId)"
      @dragend="$emit('drag-end')"
      @dragover="$emit('drag-over', $event, index, groupId)"
    >
      <!-- 编辑模式：选择框 -->
      <div class="col-checkbox" v-if="editMode">
        <input 
          type="checkbox" 
          :checked="selectedFunds.includes(fund.fund_code)"
          @change="$emit('toggle-select', fund.fund_code)"
          class="checkbox"
        />
      </div>
      
      <!-- 编辑模式：拖拽手柄 -->
      <div class="col-drag" v-if="editMode">
        <span class="drag-handle">⋮⋮</span>
      </div>

      <!-- 基金名称/代码 -->
      <div class="col-name" @click="!editMode && $emit('view-fund', fund.fund_code)">
        <div class="fund-name">{{ fund.fund_name }}</div>
        <div class="fund-code">{{ fund.fund_code }}</div>
      </div>

      <!-- 最新净值 -->
      <div class="col-nav">
        <div class="nav-value">{{ fund.net_worth || fund.estimate_value || '--' }}</div>
        <div class="nav-date">{{ fund.net_worth_date || fund.estimate_time || '' }}</div>
      </div>

      <!-- 日涨跌幅 -->
      <div class="col-change" :class="getChangeClass(fund.estimate_change)">
        {{ formatChange(fund.estimate_change) }}
      </div>

      <!-- 操作按钮 -->
      <div class="col-action" v-if="!editMode">
        <button 
          v-if="addToRealtimeMode"
          class="btn-icon btn-add-realtime" 
          @click.stop="$emit('add-to-realtime', fund)" 
          title="添加到实时估值"
        >
          +
        </button>
        <button 
          v-else
          class="btn-icon btn-remove" 
          @click.stop="$emit('remove-fund', fund.fund_code)" 
          title="移除"
        >
          ✕
        </button>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'FundListItems',
  props: {
    funds: { type: Array, default: () => [] },
    editMode: { type: Boolean, default: false },
    selectedFunds: { type: Array, default: () => [] },
    draggingIndex: { type: Object, default: null },
    groupId: { type: [Number, null], default: null },
    addToRealtimeMode: { type: Boolean, default: false }
  },
  emits: ['toggle-select', 'view-fund', 'remove-fund', 'drag-start', 'drag-end', 'drag-over', 'drop', 'add-to-realtime'],
  methods: {
    isDragging(index) {
      return this.draggingIndex && 
             this.draggingIndex.index === index && 
             this.draggingIndex.groupId === this.groupId
    },
    formatChange(change) {
      if (!change && change !== 0) return '--'
      const num = parseFloat(change)
      if (isNaN(num)) return change
      const sign = num > 0 ? '+' : ''
      return `${sign}${num.toFixed(2)}%`
    },
    getChangeClass(change) {
      if (!change && change !== 0) return ''
      const num = parseFloat(change)
      if (isNaN(num)) return ''
      if (num > 0) return 'change-up'
      if (num < 0) return 'change-down'
      return 'change-flat'
    }
  }
}
</script>

<style scoped>
.fund-list-items {
  min-height: 20px;
}

.list-item {
  display: flex;
  align-items: center;
  padding: 9px 12px;
  gap: 8px;
  border-bottom: 1px solid var(--glass-border-subtle);
  transition: background-color 0.16s ease;
  cursor: pointer;
}

.list-item:last-child { border-bottom: none; }
.list-item:hover { background: var(--glass-bg-hover); }
.list-item.selected { background: var(--accent-primary-soft); }
.list-item.dragging { opacity: 0.5; background: var(--accent-primary-soft); }

.col-checkbox { width: 24px; flex-shrink: 0; }
.col-drag { width: 20px; flex-shrink: 0; }
.col-name { flex: 1; min-width: 0; overflow: hidden; }
.col-nav { width: 65px; flex-shrink: 0; text-align: right; font-variant-numeric: tabular-nums; }
.col-change { width: 62px; flex-shrink: 0; text-align: right; font-weight: 700; font-size: 12px; font-variant-numeric: tabular-nums; }
.col-action { width: 28px; flex-shrink: 0; display: flex; justify-content: flex-end; }

.fund-name {
  color: var(--text-primary);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.fund-code { color: var(--text-tertiary); font-size: 10.5px; margin-top: 1px; font-variant-numeric: tabular-nums; }
.nav-value { color: var(--text-primary); font-size: 12px; font-weight: 600; }
.nav-date { color: var(--text-tertiary); font-size: 10px; margin-top: 1px; }

.change-up { color: var(--up-color); }
.change-down { color: var(--down-color); }
.change-flat { color: var(--flat-color); }

.checkbox { width: 15px; height: 15px; cursor: pointer; accent-color: var(--accent-primary); }

.drag-handle { cursor: grab; color: var(--text-tertiary); font-size: 14px; user-select: none; }
.drag-handle:active { cursor: grabbing; }

.btn-icon {
  width: 22px;
  height: 22px;
  border: none;
  border-radius: var(--radius-pill);
  background: transparent;
  cursor: pointer;
  font-size: 11px;
  color: var(--text-tertiary);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.16s ease;
}

.btn-icon:hover { background: var(--up-bg); color: var(--up-color); }

.btn-add-realtime {
  font-size: 15px;
  font-weight: 700;
  color: var(--down-color);
}

.btn-add-realtime:hover {
  background: var(--down-bg);
  color: var(--down-color);
}
</style>
