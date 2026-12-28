import { onMounted, onUnmounted, ref, watch, nextTick } from 'vue'
import * as echarts from './charts'

const isDarkRef = ref(
  typeof document !== 'undefined' &&
  document.documentElement.getAttribute('data-theme') === 'dark'
)

let observer = null
let observerUsers = 0

function retainThemeObserver() {
  if (typeof document === 'undefined') return
  observerUsers += 1
  if (!observer) {
    isDarkRef.value = document.documentElement.getAttribute('data-theme') === 'dark'
    observer = new MutationObserver(() => {
      isDarkRef.value = document.documentElement.getAttribute('data-theme') === 'dark'
    })
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-theme']
    })
  }
}

function releaseThemeObserver() {
  observerUsers = Math.max(0, observerUsers - 1)
  if (observerUsers === 0 && observer) {
    observer.disconnect()
    observer = null
  }
}

export function useIsDark() {
  onMounted(retainThemeObserver)
  onUnmounted(releaseThemeObserver)
  return isDarkRef
}

/**
 * 统一金融图表色板（浅色/深色双主题）
 * 主色克制金融蓝 + 中性灰辅助阶 + A股红涨绿跌
 */
export function getChartPalette(dark = isDarkRef.value) {
  return dark
    ? {
        primary: '#3b82f6',
        primarySoft: 'rgba(59, 130, 246, 0.14)',
        primaryArea: 'rgba(59, 130, 246, 0.12)',
        primaryLight: '#60a5fa',
        primaryTint: '#1e3a5f',
        secondary: '#64748b',
        muted: '#475569',
        mutedLight: '#334155',
        up: '#f87171',
        upArea: 'rgba(248, 113, 113, 0.12)',
        down: '#34d399',
        downArea: 'rgba(52, 211, 153, 0.12)',
        warning: '#fbbf24',
        textPrimary: '#f1f5f9',
        textSecondary: '#94a3b8',
        textMuted: '#64748b',
        splitLine: '#1d2738',
        axisLine: '#232e40',
        surface: '#131a26',
        border: '#232e40',
        tooltipBg: '#182130',
        tooltipBorder: '#2a364a',
        tooltipShadow: '0 8px 24px rgba(0, 0, 0, 0.45)',
        pointerShadow: 'rgba(59, 130, 246, 0.08)',
        radarSplit: ['#131a26', '#161f2e'],
        // 统一克制多序列色板（主蓝 -> 浅蓝 -> 中性蓝灰 -> 浅灰）
        series: ['#3b82f6', '#60a5fa', '#94a3b8', '#475569', '#0ea5e9', '#cbd5e1'],
        holder: {
          institution: '#3b82f6',
          individual: '#93c5fd',
          internal: '#64748b'
        },
        asset: ['#3b82f6', '#64748b', '#93c5fd', '#cbd5e1', '#0ea5e9', '#475569'],
        assetOther: '#334155'
      }
    : {
        primary: '#2563eb',
        primarySoft: 'rgba(37, 99, 235, 0.08)',
        primaryArea: 'rgba(37, 99, 235, 0.08)',
        primaryLight: '#93c5fd',
        primaryTint: '#dbeafe',
        secondary: '#64748b',
        muted: '#94a3b8',
        mutedLight: '#cbd5e1',
        up: '#e53935',
        upArea: 'rgba(229, 57, 53, 0.08)',
        down: '#00a870',
        downArea: 'rgba(0, 168, 112, 0.08)',
        warning: '#d97706',
        textPrimary: '#0f172a',
        textSecondary: '#475569',
        textMuted: '#94a3b8',
        splitLine: '#eef2f6',
        axisLine: '#e2e8f0',
        surface: '#ffffff',
        border: '#e8ecf2',
        tooltipBg: '#ffffff',
        tooltipBorder: '#e2e8f0',
        tooltipShadow: '0 8px 24px -6px rgba(15, 23, 42, 0.14)',
        pointerShadow: 'rgba(37, 99, 235, 0.05)',
        radarSplit: ['#ffffff', '#f8fafc'],
        series: ['#2563eb', '#64748b', '#93c5fd', '#0ea5e9', '#cbd5e1', '#1d4ed8'],
        holder: {
          institution: '#2563eb',
          individual: '#93c5fd',
          internal: '#cbd5e1'
        },
        asset: ['#2563eb', '#93c5fd', '#64748b', '#0ea5e9', '#cbd5e1', '#475569'],
        assetOther: '#e2e8f0'
      }
}

export function baseTooltip(dark = isDarkRef.value, extra = {}) {
  const p = getChartPalette(dark)
  return {
    trigger: 'axis',
    confine: true,
    backgroundColor: p.tooltipBg,
    borderColor: p.tooltipBorder,
    borderWidth: 1,
    padding: [8, 12],
    textStyle: {
      color: p.textPrimary,
      fontSize: 12,
      fontFamily: "'Inter', 'DIN Alternate', 'Roboto', 'PingFang SC', sans-serif"
    },
    extraCssText: `border-radius: 8px; box-shadow: ${p.tooltipShadow}; font-variant-numeric: tabular-nums;`,
    axisPointer: {
      type: 'line',
      lineStyle: { color: p.axisLine, width: 1, type: 'dashed' },
      shadowStyle: { color: p.pointerShadow }
    },
    ...extra
  }
}

export function baseLegend(dark = isDarkRef.value, extra = {}) {
  const p = getChartPalette(dark)
  return {
    bottom: 0,
    icon: 'roundRect',
    itemWidth: 10,
    itemHeight: 3,
    itemGap: 14,
    textStyle: { color: p.textSecondary, fontSize: 11.5 },
    ...extra
  }
}

export function baseAxisLabel(dark = isDarkRef.value, extra = {}) {
  const p = getChartPalette(dark)
  return {
    color: p.textMuted,
    fontSize: 11,
    fontFamily: "'Inter', 'DIN Alternate', 'Roboto', sans-serif",
    ...extra
  }
}

export function baseSplitLine(dark = isDarkRef.value) {
  const p = getChartPalette(dark)
  return {
    show: true,
    lineStyle: { type: 'dashed', color: p.splitLine, width: 1 }
  }
}

export function flatBarRadius(isTop = true) {
  return isTop ? [3, 3, 0, 0] : [0, 0, 0, 0]
}

export function hexToRgba(hex, alpha) {
  if (!hex || typeof hex !== 'string' || !hex.startsWith('#')) return hex
  const clean = hex.replace('#', '')
  const num = parseInt(clean, 16)
  return `rgba(${(num >> 16) & 255}, ${(num >> 8) & 255}, ${num & 255}, ${alpha})`
}

/**
 * 统一的 ECharts 生命周期 hook：
 * - 自动 init / setOption / dispose
 * - 使用 ResizeObserver 监听容器尺寸变化（告别匿名 window resize 泄漏）
 * - 自动响应 light / dark 主题切换重绘
 */
export function useEChart(elRef, getOption, watchSources = []) {
  const isDark = useIsDark()
  let instance = null
  let ro = null

  const render = () => {
    const el = elRef.value
    if (!el) return
    if (el.clientWidth === 0 || el.clientHeight === 0) return

    const option = getOption(isDark.value)
    if (!option) {
      if (instance) {
        instance.clear()
      }
      return
    }

    if (!instance || instance.getDom() !== el) {
      instance?.dispose()
      instance = echarts.init(el)
    }
    instance.setOption({ backgroundColor: 'transparent', ...option }, true)
    instance.resize()
  }

  let resizeRaf = 0
  const bindObserver = () => {
    ro?.disconnect()
    const el = elRef.value
    if (!el || typeof ResizeObserver === 'undefined') return
    ro = new ResizeObserver(() => {
      if (resizeRaf) cancelAnimationFrame(resizeRaf)
      resizeRaf = requestAnimationFrame(() => {
        resizeRaf = 0
        if (!el.clientWidth || !el.clientHeight) return
        if (!instance) render()
        else instance.resize()
      })
    })
    ro.observe(el)
  }

  onMounted(() => {
    nextTick(() => {
      bindObserver()
      render()
    })
  })

  watch(elRef, () => {
    nextTick(() => {
      bindObserver()
      render()
    })
  })

  watch([isDark, ...watchSources], () => {
    nextTick(render)
  }, { deep: true })

  onUnmounted(() => {
    if (resizeRaf) cancelAnimationFrame(resizeRaf)
    ro?.disconnect()
    ro = null
    instance?.dispose()
    instance = null
  })

  return { render }
}

// Keep the full disclosure history visible until the user narrows the range.
export function historyZoom(count, dark, bottom = 26) {
  if (count <= 8) return []
  const p = getChartPalette(dark)
  return [{
    type: 'slider', xAxisIndex: 0, bottom, height: 14, left: 18, right: 18,
    showDetail: false, brushSelect: false, borderColor: p.axisLine,
    textStyle: { color: p.textSecondary }, handleStyle: { color: p.primary }
  }]
}
