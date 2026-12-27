<template>
  <div
    ref="trackRef"
    class="ff-segmented"
    role="tablist"
    :aria-label="ariaLabel"
    :class="[`ff-segmented--${size}`, { 'ff-segmented--block': block }]"
    @click.stop
  >
    <span
      class="ff-segmented-thumb"
      aria-hidden="true"
      :style="thumbStyle"
    ></span>
    <button
      v-for="item in items"
      :key="item.value"
      type="button"
      role="tab"
      :aria-selected="modelValue === item.value"
      class="ff-segmented-item"
      :class="{ 'is-active': modelValue === item.value }"
      @click.stop="select(item.value)"
    >
      <slot name="item" :item="item" :active="modelValue === item.value">
        {{ item.label }}
      </slot>
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

export interface SegmentedItem {
  value: string
  label: string
}

const props = withDefaults(defineProps<{
  modelValue: string
  items: SegmentedItem[]
  ariaLabel?: string
  size?: 'xs' | 'sm' | 'md'
  block?: boolean
}>(), {
  ariaLabel: '切换选项',
  size: 'sm',
  block: false
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const trackRef = ref<HTMLElement | null>(null)
const thumbLeft = ref(0)
const thumbWidth = ref(0)
const ready = ref(false)

const activeIndex = computed(() =>
  Math.max(0, props.items.findIndex((i) => i.value === props.modelValue))
)

const thumbStyle = computed(() => ({
  transform: `translate3d(${thumbLeft.value}px, 0, 0)`,
  width: `${thumbWidth.value}px`,
  opacity: thumbWidth.value > 0 ? 1 : 0,
  transition: ready.value
    ? 'transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), width 0.2s cubic-bezier(0.22, 1, 0.36, 1)'
    : 'none'
}))

const measure = () => {
  const track = trackRef.value
  if (!track) return
  const buttons = track.querySelectorAll<HTMLButtonElement>('.ff-segmented-item')
  const activeBtn = buttons[activeIndex.value]
  if (!activeBtn) return
  thumbLeft.value = activeBtn.offsetLeft - 3
  thumbWidth.value = activeBtn.offsetWidth
}

const select = (value: string) => {
  if (value !== props.modelValue) {
    emit('update:modelValue', value)
  }
}

let ro: ResizeObserver | null = null

onMounted(async () => {
  await nextTick()
  measure()
  requestAnimationFrame(() => {
    ready.value = true
  })
  if (trackRef.value) {
    ro = new ResizeObserver(measure)
    ro.observe(trackRef.value)
  }
})

watch([() => props.modelValue, () => props.items], async () => {
  await nextTick()
  measure()
}, { deep: true })

onUnmounted(() => {
  ro?.disconnect()
})
</script>

<style scoped>
.ff-segmented {
  position: relative;
  display: inline-flex;
  align-items: center;
  padding: 3px;
  border-radius: var(--radius-md);
  background: var(--bg-muted);
  user-select: none;
  -webkit-user-select: none;
  flex-shrink: 0;
}

.ff-segmented--block {
  display: flex;
  width: 100%;
}

.ff-segmented--block .ff-segmented-item {
  flex: 1;
}

.ff-segmented-thumb {
  position: absolute;
  top: 3px;
  bottom: 3px;
  left: 3px;
  border-radius: calc(var(--radius-md) - 2px);
  background: var(--bg-surface);
  box-shadow: var(--shadow-control);
  pointer-events: none;
  z-index: 0;
}

html[data-theme="dark"] .ff-segmented-thumb {
  background: #243044;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
}

.ff-segmented-item {
  position: relative;
  z-index: 1;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-weight: 500;
  border-radius: calc(var(--radius-md) - 2px);
  cursor: pointer;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  transition: color 0.15s ease;
}

.ff-segmented--xs .ff-segmented-item {
  height: 22px;
  padding: 0 8px;
  font-size: 11.5px;
}

.ff-segmented--sm .ff-segmented-item {
  height: 26px;
  padding: 0 10px;
  font-size: 12px;
}

.ff-segmented--md .ff-segmented-item {
  height: 30px;
  padding: 0 13px;
  font-size: 12.5px;
}

.ff-segmented-item:hover:not(.is-active) {
  color: var(--text-primary);
}

.ff-segmented-item.is-active {
  color: var(--text-primary);
  font-weight: 600;
}

.ff-segmented-item:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

@media (prefers-reduced-motion: reduce) {
  .ff-segmented-thumb {
    transition: none !important;
  }
}
</style>
