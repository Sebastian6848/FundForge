<template>
  <section class="ui-card sessions" aria-label="全球市场时钟">
    <div
      v-for="item in result?.data"
      :key="item.zone"
      :title="item.hours ? '常规交易时段 ' + item.hours + '（当地时间）' : item.status"
    >
      <span>{{ item.city }}</span>
      <strong>{{ clock(now, item.zone) }}</strong>
      <small :class="{ trading: item.status === '盘中' }">{{ failed ? '待刷新' : item.status }}</small>
    </div>
    <span v-if="!result">{{ failed ? '交易日历暂不可用' : '正在同步全球时钟…' }}</span>
    <button class="ui-btn" :aria-pressed="modelValue" @click="$emit('update:modelValue', !modelValue)">
      <b>↑</b>{{ modelValue ? '绿涨' : '红涨' }}<b>↓</b>{{ modelValue ? '红跌' : '绿跌' }}
    </button>
  </section>
</template>
<script setup>
import { onUnmounted, ref } from 'vue'
import { marketAPI } from '../../api'
import { clock, useFeed } from './feed'
defineProps({ modelValue: Boolean })
defineEmits(['update:modelValue'])
const now = ref(Date.now())
const timer = setInterval(() => {
  now.value = Date.now()
}, 1000)
onUnmounted(() => clearInterval(timer))
const { result, failed } = useFeed(marketAPI.sessions, 15000)
</script>
<style scoped>
.sessions,
.sessions div {
  display: flex;
  align-items: center;
  gap: 9px;
}
.sessions {
  margin-bottom: 14px;
  padding: 13px 16px;
  font-size: 13px;
  flex-wrap: wrap;
}
.sessions div {
  flex: 1;
  justify-content: center;
  border-right: 1px solid var(--border-default);
  white-space: nowrap;
}
.sessions strong {
  font: 650 16px var(--font-num);
}
small {
  color: var(--text-secondary);
  font-size: 11px;
}
small::before {
  content: '';
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-tertiary);
  margin-right: 4px;
}
.trading::before {
  background: #00a870;
}
button {
  margin-left: auto;
  gap: 3px;
  font-size: 12px;
}
b {
  color: var(--up);
}
b + b {
  color: var(--down);
}
@media (max-width: 1070px) {
  .sessions {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
  }
  .sessions div {
    border: 0;
  }
  button {
    margin: auto;
  }
}
</style>
