/**
 * Liquid Glass Optics Engine (Vue 3 adaptation of 0kzh/glisse)
 *
 * Implements Glisse's optical pipeline natively in Vue 3:
 * 1. Directional specular rim lighting (`rimMap`) for panes, cards, sidebars, toolbars
 * 2. Top/bottom along-edge specular glow (`alongRimMap`) for EVERY button, nav item, field & pill
 * 3. Snell's-law squircle bezel SVG `feDisplacementMap` refraction (Chromium / Edge)
 * 4. Pointer-tracking press glow (`--lg-x`, `--lg-y`, `data-pressed`)
 * 5. Automatic MutationObserver (including `class` changes), ResizeObserver & theme sync
 */

interface Shape {
  width: number
  height: number
  radius: number
  exponent: number
}

interface EdgeInfo {
  distance: number
  x: number
  y: number
}

type Colour = readonly [number, number, number, number]

const RIM_WIDTH = 1.65
const EDGE_WIDTH = 0.75
const GLOW = 0.42
const GLOW_FALL = 2.6
const GLOW_REACH = 9

// Snell's-law squircle bezel refraction lookup table (ported from glisse/src/internal/lens.ts)
const BEZEL = (() => {
  const samples = new Float32Array(128)
  let most = 0
  for (let i = 0; i < samples.length; i++) {
    const t = Math.max(0.004, i / (samples.length - 1))
    const surface = Math.pow(Math.max(0, 1 - Math.pow(1 - t, 4)), 0.25)
    const incident = Math.atan(Math.pow(1 - t, 3) / Math.max(1e-4, Math.pow(surface, 3)))
    const refracted = Math.asin(Math.min(1, Math.sin(incident) / 1.5))
    samples[i] = Math.tan(incident - refracted) * (0.6 + surface)
    if (samples[i] > most) most = samples[i]
  }
  return Array.from(samples, (s) => (most > 0 ? s / most : 0))
})()

function bezelCurve(t: number): number {
  const at = clamp(t, 0, 1) * (BEZEL.length - 1)
  const lower = Math.floor(at)
  const upper = Math.min(lower + 1, BEZEL.length - 1)
  return BEZEL[lower] + (BEZEL[upper] - BEZEL[lower]) * (at - lower)
}

const GLASS_PANE_SELECTOR = [
  '.glass-card',
  '.glass-panel',
  '.nav-sidebar',
  '.workspace-topbar',
  '.drawer-panel',
  '.market-section',
  '.watchlist-container',
  '.flash-news-container',
  '.sector-rank-container',
  '.gold-modal',
  '.welcome-container',
  '.bento-grid > .card',
  '.modal-content',
  '.research-dashboard .metric-card',
  '.research-dashboard .panel',
  '.lg-pane'
].join(', ')

// Note: `.nav-item` matches ALL sidebar buttons (not just `.active`), so every button
// always renders as a real Liquid Glass pill with specular edge lighting.
const GLASS_ALONG_SELECTOR = [
  '.lg-field',
  '.lg-segmented',
  '.search-input',
  '.action-pill-ghost',
  '.icon-pill-btn',
  '.glass-btn',
  '.nav-item',
  '.theme-card',
  '.collapse-btn',
  '.refresh-btn',
  '.expand-btn',
  '.btn-compare-toggle',
  '.index-card',
  '.gold-card'
].join(', ')

// Surfaces that receive live Chromium SVG `feDisplacementMap` refraction over backdrop
const GLASS_REFRACT_SELECTOR = [
  '.nav-sidebar',
  '.workspace-topbar',
  '.drawer-panel',
  '.gold-modal',
  '.modal-content'
].join(', ')

const GLASS_INTERACTIVE_SELECTOR = [
  '.action-pill-ghost',
  '.action-pill-primary',
  '.icon-pill-btn',
  '.glass-btn',
  '.nav-item',
  '.theme-card',
  '.refresh-btn',
  '.expand-btn',
  '.btn-compare-toggle',
  '.index-card',
  '.gold-card',
  '.lg-interactive'
].join(', ')

const rimCache = new Map<string, string>()
const lensFilters = new Map<string, string>()
let svgDefs: SVGDefsElement | null = null
let paletteCtx: CanvasRenderingContext2D | null | undefined
let childObserver: MutationObserver | null = null
let themeObserver: MutationObserver | null = null
let resizeObserver: ResizeObserver | null = null
let initialized = false
let filterSeq = 0

const observedElements = new WeakMap<HTMLElement, 'pane' | 'along'>()
const refractedElements = new WeakSet<HTMLElement>()
const interactiveBound = new WeakSet<HTMLElement>()
const pendingRaf = new Set<HTMLElement>()
let rafId = 0

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))

function isChromium(): boolean {
  if (typeof navigator === 'undefined') return false
  return /Chrom(?:e|ium)\//.test(navigator.userAgent)
}

function reducedGlass(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return true
  return window.matchMedia('(prefers-reduced-transparency: reduce), (prefers-contrast: more)').matches
}

function ensureSvgDefs(): SVGDefsElement {
  if (svgDefs && svgDefs.isConnected) return svgDefs
  const ns = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(ns, 'svg')
  svg.setAttribute('aria-hidden', 'true')
  svg.setAttribute('data-glisse-defs', '')
  svg.style.cssText = 'position:fixed;width:0;height:0;overflow:hidden;pointer-events:none;z-index:-1;'
  const defs = document.createElementNS(ns, 'defs')
  svg.appendChild(defs)
  document.body.appendChild(svg)
  svgDefs = defs
  return defs
}

function edgeOf(
  x: number,
  y: number,
  halfWidth: number,
  halfHeight: number,
  corner: number,
  exponent: number,
  out: EdgeInfo
): void {
  const ax = Math.abs(x)
  const ay = Math.abs(y)
  const qx = ax - (halfWidth - corner)
  const qy = ay - (halfHeight - corner)

  if (qx <= 0 || qy <= 0 || corner <= 0) {
    if (qx > qy) {
      out.distance = qx - corner
      out.x = 1
      out.y = 0
    } else {
      out.distance = qy - corner
      out.x = 0
      out.y = 1
    }
    return
  }

  if (exponent === 2) {
    const len = Math.hypot(qx, qy) || 1
    out.distance = len - corner
    out.x = qx / len
    out.y = qy / len
    return
  }

  const nx = qx / corner
  const ny = qy / corner
  const m = Math.max(nx, ny, 1e-6)
  const powX = Math.pow(nx / m, exponent)
  const powY = Math.pow(ny / m, exponent)
  const norm = m * Math.pow(powX + powY, 1 / exponent)
  out.distance = (norm - 1) * corner

  const gx = Math.pow(nx / m, exponent - 1)
  const gy = Math.pow(ny / m, exponent - 1)
  const glen = Math.hypot(gx, gy) || 1
  out.x = gx / glen
  out.y = gy / glen
}

function parseColour(ctx: CanvasRenderingContext2D, colour: string): Colour {
  ctx.fillStyle = '#0000'
  ctx.fillStyle = colour
  const value = String(ctx.fillStyle)
  if (value.startsWith('#')) {
    return [
      parseInt(value.slice(1, 3), 16),
      parseInt(value.slice(3, 5), 16),
      parseInt(value.slice(5, 7), 16),
      1
    ]
  }
  const [r = 0, g = 0, b = 0, a = 1] = (value.match(/[\d.]+/g) ?? []).map(Number)
  return [r, g, b, a]
}

function rimMap(shape: Shape, shine: number, density: number, edge: Colour) {
  const { width, height, radius, exponent } = shape
  const columns = Math.max(1, Math.round(width * density))
  const rows = Math.max(1, Math.round(height * density))
  const data = new Uint8ClampedArray(columns * rows * 4)
  const halfWidth = width / 2
  const halfHeight = height / 2
  const corner = clamp(radius, 0, Math.min(halfWidth, halfHeight))
  const half = 0.5 / density
  const at: EdgeInfo = { distance: 0, x: 0, y: 0 }
  const band = 2 * RIM_WIDTH + 2 / density

  for (let row = 0; row < rows; row++) {
    const y = ((row + 0.5) / rows) * height - halfHeight
    const down = halfHeight - Math.abs(y)
    const inner = down > band ? halfWidth - Math.max(band, down < corner ? corner : 0) : 0
    const from = inner > 0 ? Math.ceil(((halfWidth - inner) / width) * columns) : columns
    const to = columns - from

    for (let column = 0; column < columns; column++) {
      if (column === from && to > from) column = to
      const x = ((column + 0.5) / columns) * width - halfWidth
      edgeOf(x, y, halfWidth, halfHeight, corner, exponent, at)
      const depth = -at.distance
      if (depth < -half || depth > 2 * RIM_WIDTH) continue

      const nx = Math.sign(x) * at.x
      const ny = Math.sign(y) * at.y
      // Bright key light from upper-left + softer specular echo from lower-right
      const diag = nx + ny
      const facing = Math.abs(diag)
      const keyBoost = diag < 0 ? 1.0 : 0.72
      const along = Math.max(0, depth) / (RIM_WIDTH * Math.sqrt(Math.max(1, facing)))
      const cover = clamp((depth + half) * density, 0, 1)
      const lined = clamp((Math.min(EDGE_WIDTH, depth + half) - Math.max(0, depth - half)) * density, 0, 1)
      const light =
        along < 1
          ? shine * keyBoost * Math.pow(Math.min(1, facing), 1.35) * (1 - Math.pow(along, 1.4)) * cover
          : 0
      const line = edge[3] * lined * (1 - light)
      const alpha = light + line
      if (alpha <= 0) continue

      const i = (row * columns + column) * 4
      data[i] = Math.round((255 * light + edge[0] * line) / alpha)
      data[i + 1] = Math.round((255 * light + edge[1] * line) / alpha)
      data[i + 2] = Math.round((255 * light + edge[2] * line) / alpha)
      data[i + 3] = Math.round(255 * alpha)
    }
  }
  return { columns, rows, data }
}

function alongRimMap(shape: Shape, shine: number, density: number) {
  const { width, height, radius, exponent } = shape
  const columns = Math.max(1, Math.round(width * density))
  const rows = Math.max(1, Math.round(height * density))
  const data = new Uint8ClampedArray(columns * rows * 4)
  const halfWidth = width / 2
  const halfHeight = height / 2
  const corner = clamp(radius, 0, Math.min(halfWidth, halfHeight))
  const half = 0.5 / density
  const at: EdgeInfo = { distance: 0, x: 0, y: 0 }
  const band = GLOW_REACH + 2 / density

  for (let row = 0; row < rows; row++) {
    const y = ((row + 0.5) / rows) * height - halfHeight
    if (halfHeight - Math.abs(y) > band) continue

    for (let column = 0; column < columns; column++) {
      const x = ((column + 0.5) / columns) * width - halfWidth
      edgeOf(x, y, halfWidth, halfHeight, corner, exponent, at)
      const depth = -at.distance
      if (depth < -half || depth > GLOW_REACH) continue

      const facing = at.y
      if (facing <= 0) continue

      const topBoost = y < 0 ? 1.0 : 0.65
      const inside = Math.max(0, depth)
      const along = inside / RIM_WIDTH
      const line = along < 1 ? 1 - Math.pow(along, 1.4) : 0
      const glow = GLOW * Math.exp(-inside / GLOW_FALL) * (1 - inside / GLOW_REACH)
      const alpha =
        shine * topBoost * Math.pow(facing, 2.4) * Math.max(line, glow) * clamp((depth + half) * density, 0, 1)
      if (alpha <= 0) continue

      const i = (row * columns + column) * 4
      data[i] = 255
      data[i + 1] = 255
      data[i + 2] = 255
      data[i + 3] = Math.round(255 * alpha)
    }
  }
  return { columns, rows, data }
}

/** Build a real Snell's-law SVG displacement lens filter for Chromium backdrop-filter refraction. */
function buildRefractionFilter(width: number, height: number, radius: number): string {
  const key = `${Math.round(width / 12) * 12}x${Math.round(height / 12) * 12}r${Math.round(radius / 4) * 4}`
  const existing = lensFilters.get(key)
  if (existing) return existing

  const w = Math.max(48, Math.round(width))
  const h = Math.max(48, Math.round(height))
  const mapW = Math.min(200, Math.max(64, Math.round(w / 4)))
  const mapH = Math.min(200, Math.max(64, Math.round(h / 4)))
  const scaleX = mapW / w
  const scaleY = mapH / h
  const r = clamp(radius * Math.min(scaleX, scaleY), 2, Math.min(mapW, mapH) / 2)
  const depth = clamp(Math.min(mapW, mapH) * 0.24, 6, 18)

  const canvas = document.createElement('canvas')
  canvas.width = mapW
  canvas.height = mapH
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  const img = ctx.createImageData(mapW, mapH)
  const out = img.data
  const halfW = mapW / 2
  const halfH = mapH / 2
  const edge: EdgeInfo = { distance: 0, x: 0, y: 0 }

  for (let py = 0; py < mapH; py++) {
    for (let px = 0; px < mapW; px++) {
      const x = px + 0.5 - halfW
      const y = py + 0.5 - halfH
      edgeOf(x, y, halfW, halfH, r, 2, edge)
      const inside = -edge.distance
      let dx = 0
      let dy = 0
      if (inside > 0 && inside < depth) {
        const t = inside / depth
        const bend = bezelCurve(t)
        dx = -Math.sign(x) * edge.x * bend
        dy = -Math.sign(y) * edge.y * bend
      }
      const idx = (py * mapW + px) * 4
      out[idx] = Math.round(clamp(128 + dx * 127, 0, 255))
      out[idx + 1] = Math.round(clamp(128 + dy * 127, 0, 255))
      out[idx + 2] = 128
      out[idx + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
  const dataUrl = canvas.toDataURL('image/png')

  const id = `lg-refract-${++filterSeq}`
  const ns = 'http://www.w3.org/2000/svg'
  const defs = ensureSvgDefs()
  const filter = document.createElementNS(ns, 'filter')
  filter.setAttribute('id', id)
  filter.setAttribute('x', '0%')
  filter.setAttribute('y', '0%')
  filter.setAttribute('width', '100%')
  filter.setAttribute('height', '100%')
  filter.setAttribute('color-interpolation-filters', 'sRGB')

  const feImg = document.createElementNS(ns, 'feImage')
  feImg.setAttribute('href', dataUrl)
  feImg.setAttribute('result', 'dispMap')
  feImg.setAttribute('preserveAspectRatio', 'none')

  const feDisp = document.createElementNS(ns, 'feDisplacementMap')
  feDisp.setAttribute('in', 'SourceGraphic')
  feDisp.setAttribute('in2', 'dispMap')
  feDisp.setAttribute('scale', '22')
  feDisp.setAttribute('xChannelSelector', 'R')
  feDisp.setAttribute('yChannelSelector', 'G')
  feDisp.setAttribute('result', 'bent')

  const feBlur = document.createElementNS(ns, 'feGaussianBlur')
  feBlur.setAttribute('in', 'bent')
  feBlur.setAttribute('stdDeviation', '0.6')

  filter.appendChild(feImg)
  filter.appendChild(feDisp)
  filter.appendChild(feBlur)
  defs.appendChild(filter)

  if (lensFilters.size > 24) {
    const firstKey = lensFilters.keys().next().value
    if (firstKey) lensFilters.delete(firstKey)
  }
  lensFilters.set(key, id)
  return id
}

function getShape(el: HTMLElement, style: CSSStyleDeclaration): Shape | null {
  const width = Math.round(el.offsetWidth)
  const height = Math.round(el.offsetHeight)
  if (width < 12 || height < 12) return null
  const radius = parseFloat(style.borderTopLeftRadius) || 0
  const cornerShape =
    style.getPropertyValue('--lg-corner-shape').trim() || style.getPropertyValue('corner-shape').trim()
  const supportsCornerShape =
    typeof CSS !== 'undefined' && typeof CSS.supports === 'function' && CSS.supports('corner-shape', 'squircle')
  const exponent = supportsCornerShape && cornerShape === 'squircle' ? 4 : 2
  return { width, height, radius, exponent }
}

function paintRim(el: HTMLElement, mode: 'pane' | 'along'): void {
  if (reducedGlass()) {
    el.removeAttribute('data-rim')
    el.style.removeProperty('--lg-rim')
    el.style.removeProperty('--lg-refract-url')
    return
  }

  paletteCtx ??= document.createElement('canvas').getContext('2d')
  if (!paletteCtx) return

  const style = getComputedStyle(el)
  const shape = getShape(el, style)
  if (!shape) return

  const density = shape.width * shape.height > 320000 ? 1 : Math.min(window.devicePixelRatio || 1, 2)
  const isAlong = mode === 'along'
  const rawShine = parseFloat(style.getPropertyValue(isAlong ? '--lg-field-shine' : '--lg-rim-shine'))
  const shine = Number.isFinite(rawShine) ? clamp(rawShine, 0, 1) : isAlong ? 0.78 : 0.72
  const edge = isAlong
    ? null
    : parseColour(paletteCtx, style.getPropertyValue('--lg-edge').trim() || 'rgba(255,255,255,0.45)')

  const corner = clamp(shape.radius, 0, Math.min(shape.width, shape.height) / 2)
  const past = isAlong ? GLOW_REACH : 4
  const minSlice = 2 * (corner + past) + 2
  const sliceW = shape.width > minSlice + 24
  const sliceH = shape.height > minSlice + 24
  const tile: Shape = {
    width: sliceW ? Math.ceil(minSlice) : shape.width,
    height: sliceH ? Math.ceil(minSlice) : shape.height,
    radius: corner,
    exponent: shape.exponent
  }

  const tileKey = [
    tile.width,
    tile.height,
    tile.radius,
    tile.exponent,
    shine.toFixed(2),
    edge ? edge.join(',') : 'along',
    density
  ].join('|')
  let tileUrl = rimCache.get(tileKey)
  if (!tileUrl) {
    const map = edge ? rimMap(tile, shine, density, edge) : alongRimMap(tile, shine, density)
    const canvas = document.createElement('canvas')
    canvas.width = map.columns
    canvas.height = map.rows
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    const img = ctx.createImageData(map.columns, map.rows)
    img.data.set(map.data)
    ctx.putImageData(img, 0, 0)
    tileUrl = canvas.toDataURL('image/png')
    if (rimCache.size > 140) {
      const oldest = rimCache.keys().next().value
      if (oldest) rimCache.delete(oldest)
    }
    rimCache.set(tileKey, tileUrl)
  }

  let finalUrl = tileUrl
  if (sliceW || sliceH) {
    const segs = (size: number, tiled: number, stretched: boolean): Array<[number, number, number, number]> => {
      const end = stretched ? (tiled - 2) / 2 : size / 2
      const list: Array<[number, number, number, number]> = [
        [0, end, 0, end],
        [size - end, end, tiled - end, end]
      ]
      if (stretched) list.push([end, size - 2 * end, end, 2])
      return list
    }
    let pieces = ''
    for (const [x, w, fx, ox] of segs(shape.width, tile.width, sliceW)) {
      for (const [y, h, fy, oy] of segs(shape.height, tile.height, sliceH)) {
        pieces += `<svg x='${x}' y='${y}' width='${w}' height='${h}' viewBox='${fx} ${fy} ${ox} ${oy}' preserveAspectRatio='none'><use href='#t'/></svg>`
      }
    }
    finalUrl =
      'data:image/svg+xml,' +
      encodeURIComponent(
        `<svg xmlns='http://www.w3.org/2000/svg' width='${shape.width}' height='${shape.height}'>` +
          `<defs><image id='t' width='${tile.width}' height='${tile.height}' preserveAspectRatio='none' href='${tileUrl}'/></defs>${pieces}</svg>`
      )
  }

  el.style.setProperty('--lg-rim', `url("${finalUrl}")`)
  el.setAttribute('data-rim', isAlong ? 'along' : 'pane')

  // Apply real Chromium optical bezel refraction on primary floating shells
  if (isChromium() && refractedElements.has(el)) {
    const filterId = buildRefractionFilter(shape.width, shape.height, corner)
    if (filterId) {
      el.style.setProperty('--lg-refract-url', `url(#${filterId})`)
      el.setAttribute('data-refract', '')
    }
  }
}

function schedulePaint(el: HTMLElement): void {
  pendingRaf.add(el)
  if (!rafId) {
    rafId = requestAnimationFrame(() => {
      rafId = 0
      const batch = [...pendingRaf]
      pendingRaf.clear()
      for (const item of batch) {
        if (!item.isConnected) continue
        const mode = observedElements.get(item)
        if (mode) paintRim(item, mode)
      }
    })
  }
}

function bindInteractive(el: HTMLElement): void {
  if (interactiveBound.has(el)) return
  interactiveBound.add(el)

  const setPoint = (e: PointerEvent) => {
    const rect = el.getBoundingClientRect()
    el.style.setProperty('--lg-x', `${Math.round(e.clientX - rect.left)}px`)
    el.style.setProperty('--lg-y', `${Math.round(e.clientY - rect.top)}px`)
  }

  el.addEventListener('pointermove', setPoint)
  el.addEventListener('pointerdown', (e) => {
    setPoint(e)
    el.setAttribute('data-pressed', '')
  })
  const release = () => el.removeAttribute('data-pressed')
  el.addEventListener('pointerup', release)
  el.addEventListener('pointercancel', release)
  el.addEventListener('pointerleave', release)
}

function registerElement(el: HTMLElement): void {
  if (el.matches(GLASS_REFRACT_SELECTOR)) {
    refractedElements.add(el)
  }
  if (el.matches(GLASS_ALONG_SELECTOR)) {
    if (!observedElements.has(el)) {
      observedElements.set(el, 'along')
      resizeObserver?.observe(el)
      schedulePaint(el)
    }
  } else if (el.matches(GLASS_PANE_SELECTOR)) {
    if (!observedElements.has(el)) {
      observedElements.set(el, 'pane')
      resizeObserver?.observe(el)
      schedulePaint(el)
    }
  }
  if (el.matches(GLASS_INTERACTIVE_SELECTOR)) {
    bindInteractive(el)
  }
}

function scanNode(root: ParentNode): void {
  if (root instanceof HTMLElement) {
    registerElement(root)
  }
  root.querySelectorAll<HTMLElement>(GLASS_REFRACT_SELECTOR).forEach((el) => refractedElements.add(el))
  root.querySelectorAll<HTMLElement>(GLASS_ALONG_SELECTOR).forEach((el) => {
    if (!observedElements.has(el)) {
      observedElements.set(el, 'along')
      resizeObserver?.observe(el)
      schedulePaint(el)
    }
  })
  root.querySelectorAll<HTMLElement>(GLASS_PANE_SELECTOR).forEach((el) => {
    if (!observedElements.has(el)) {
      observedElements.set(el, 'pane')
      resizeObserver?.observe(el)
      schedulePaint(el)
    }
  })
  root.querySelectorAll<HTMLElement>(GLASS_INTERACTIVE_SELECTOR).forEach(bindInteractive)
}

function repaintAll(): void {
  document.querySelectorAll<HTMLElement>('[data-rim]').forEach((el) => {
    const mode = observedElements.get(el)
    if (mode) schedulePaint(el)
  })
}

export function initLiquidGlass(): () => void {
  if (initialized || typeof window === 'undefined') return () => {}
  initialized = true

  resizeObserver = new ResizeObserver((entries) => {
    for (const entry of entries) {
      if (entry.target instanceof HTMLElement && observedElements.has(entry.target)) {
        schedulePaint(entry.target)
      }
    }
  })

  scanNode(document)

  let scanQueued = false
  childObserver = new MutationObserver((records) => {
    let needsScan = false
    for (const r of records) {
      if (r.type === 'childList' && r.addedNodes.length > 0) {
        needsScan = true
        break
      }
      if (r.type === 'attributes' && r.target instanceof HTMLElement && observedElements.has(r.target)) {
        schedulePaint(r.target)
      }
    }
    if (needsScan && !scanQueued) {
      scanQueued = true
      requestAnimationFrame(() => {
        scanQueued = false
        scanNode(document)
      })
    }
  })
  childObserver.observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ['class']
  })

  themeObserver = new MutationObserver(repaintAll)
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme']
  })

  const mqTransparency = window.matchMedia('(prefers-reduced-transparency: reduce), (prefers-contrast: more)')
  mqTransparency.addEventListener?.('change', repaintAll)

  return () => {
    childObserver?.disconnect()
    resizeObserver?.disconnect()
    themeObserver?.disconnect()
    mqTransparency.removeEventListener?.('change', repaintAll)
    if (rafId) cancelAnimationFrame(rafId)
    initialized = false
  }
}
