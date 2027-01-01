<template>
  <section class="ff-card">
    <header v-if="title || $slots.title || $slots.actions" class="ff-card-header" :class="{ 'is-expanded': expanded }">
      <div class="ff-card-heading">
        <slot name="title">
          <h3 class="ff-card-title">{{ title }}</h3>
        </slot>
        <span v-if="meta" class="ff-card-meta tabular-nums">{{ meta }}</span>
      </div>
      <div class="ff-card-actions" @click.stop>
        <slot name="actions"></slot>
        <button
          v-if="expandable && !expanded"
          type="button"
          class="ff-expand-btn"
          title="放大查看"
          aria-label="放大查看"
          @click.stop="$emit('expand')"
        >
          <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" />
          </svg>
        </button>
      </div>
    </header>
    <div class="ff-card-body" :class="{ 'is-flush': flush }">
      <slot></slot>
    </div>
  </section>
</template>

<script setup lang="ts">
import { provide } from 'vue'

const props = withDefaults(defineProps<{
  title?: string
  meta?: string
  expandable?: boolean
  expanded?: boolean
  flush?: boolean
}>(), {
  title: '',
  meta: '',
  expandable: false,
  expanded: false,
  flush: false
})

provide('tableCard', props)

defineEmits<{
  (e: 'expand'): void
}>()
</script>

<style scoped>
.ff-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  overflow: hidden;
  min-width: 0;
}

.ff-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 18px 12px;
  border-bottom: 1px solid var(--border-subtle);
  flex-shrink: 0;
  min-height: 48px;
}

.ff-card-header.is-expanded {
  padding-right: 52px;
}

.ff-card-heading {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
  flex-wrap: wrap;
}

.ff-card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: -0.2px;
  color: var(--text-primary);
  white-space: nowrap;
}

.ff-card-meta {
  font-size: 11.5px;
  color: var(--text-tertiary);
  white-space: nowrap;
}

.ff-card-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.ff-expand-btn {
  width: 26px;
  height: 26px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-tertiary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.ff-expand-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.ff-card-body {
  flex: 1;
  min-height: 0;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.ff-card-body.is-flush {
  padding: 0;
}
</style>
