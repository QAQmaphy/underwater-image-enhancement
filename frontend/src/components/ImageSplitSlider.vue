<template>
  <div
    ref="containerRef"
    class="split-container"
    :style="{ backgroundColor: backdropColor }"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
  >
    <!-- 四角深海潜望镜 L 型取景准星 -->
    <span class="reticle tl" />
    <span class="reticle tr" />
    <span class="reticle bl" />
    <span class="reticle br" />

    <!-- 主图（若按住 Space 瞬看原图，直接切换显示原图） -->
    <img
      :src="holdOriginal ? beforeUrl : afterUrl"
      class="split-img"
      :alt="holdOriginal ? beforeLabel : afterLabel"
      draggable="false"
    />

    <!-- 原图裁切层 -->
    <div
      v-if="!holdOriginal"
      class="split-before-wrap"
      :style="{ clipPath: `inset(0 ${100 - percent}% 0 0)` }"
    >
      <img :src="beforeUrl" class="split-img" :alt="beforeLabel" draggable="false" />
    </div>

    <!-- 声呐脉冲扫描揭晓动效 (Sonar Sweep on Enhance) -->
    <div v-if="scanning || sweepActive" class="sonar-overlay" :class="{ active: scanning || sweepActive }">
      <div class="sonar-beam" />
      <svg v-if="scanning" class="sonar-rings" viewBox="0 0 200 200" aria-hidden="true">
        <circle cx="100" cy="100" r="26" class="ring r1" />
        <circle cx="100" cy="100" r="56" class="ring r2" />
        <circle cx="100" cy="100" r="86" class="ring r3" />
      </svg>
    </div>

    <!-- 悬浮状态标签 -->
    <div v-if="holdOriginal" class="hold-banner mono-num">
      <span class="hold-dot" />
      ORIGINAL PREVIEW // 松开 SPACE 返回对比
    </div>
    <template v-else>
      <span class="badge badge-left mono-num">
        <span class="b-dot orig" />
        {{ beforeLabel }}
      </span>
      <span class="badge badge-right mono-num">
        <span class="b-dot enh" />
        {{ afterLabel }}
      </span>

      <!-- 战术潜望镜十字准星滑杆 -->
      <div class="divider-line" :style="{ left: `${percent}%` }">
        <div class="divider-reticle">
          <svg viewBox="0 0 44 44" class="reticle-svg" aria-hidden="true">
            <circle cx="22" cy="22" r="19" fill="rgba(15,23,42,0.86)" stroke="#0284c7" stroke-width="1.8" />
            <circle cx="22" cy="22" r="14" fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="1" stroke-dasharray="4 3" />
            <path d="M13 22 L18 18.5 L18 25.5 Z" fill="#ffffff" />
            <path d="M31 22 L26 18.5 L26 25.5 Z" fill="#ffffff" />
            <line x1="22" y1="3" x2="22" y2="8" stroke="#38bdf8" stroke-width="1.5" />
            <line x1="22" y1="36" x2="22" y2="41" stroke="#38bdf8" stroke-width="1.5" />
          </svg>
        </div>
        <div class="pct-chip mono-num">{{ Math.round(percent) }}%</div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    beforeUrl: string
    afterUrl: string
    beforeLabel?: string
    afterLabel?: string
    backdropColor?: string
    holdOriginal?: boolean
    scanning?: boolean
  }>(),
  {
    beforeLabel: 'RAW // 原图',
    afterLabel: 'ENHANCED',
    backdropColor: 'var(--bg-sub)',
    holdOriginal: false,
    scanning: false,
  }
)

const containerRef = ref<HTMLElement | null>(null)
const percent = ref(50)
const dragging = ref(false)
const sweepActive = ref(false)
let sweepTimer: ReturnType<typeof setTimeout> | null = null

watch(
  () => props.afterUrl,
  (next, prev) => {
    if (next && next !== prev) {
      sweepActive.value = true
      if (sweepTimer) clearTimeout(sweepTimer)
      sweepTimer = setTimeout(() => {
        sweepActive.value = false
      }, 650)
    }
  }
)

function updateFromClientX(clientX: number) {
  if (props.holdOriginal) return
  const el = containerRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return
  const ratio = ((clientX - rect.left) / rect.width) * 100
  percent.value = Math.max(0, Math.min(100, ratio))
}

function onPointerDown(e: PointerEvent) {
  if (props.holdOriginal) return
  dragging.value = true
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  updateFromClientX(e.clientX)
}

function onPointerMove(e: PointerEvent) {
  if (!dragging.value) return
  updateFromClientX(e.clientX)
}

function onPointerUp(e: PointerEvent) {
  if (!dragging.value) return
  dragging.value = false
  try {
    ;(e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId)
  } catch {
    // ignore
  }
}
</script>

<style scoped>
.split-container {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  user-select: none;
  touch-action: none;
  cursor: ew-resize;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--border-hairline);
}

.split-img {
  display: block;
  width: 100%;
  height: 100%;
  max-height: 100%;
  object-fit: contain;
  pointer-events: none;
}

.split-before-wrap {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}

/* Viewfinder Corner Reticles */
.reticle {
  position: absolute;
  width: 14px;
  height: 14px;
  z-index: 6;
  pointer-events: none;
  border-color: var(--accent-sonar);
  opacity: 0.7;
  border-style: solid;
}
.reticle.tl { top: 8px; left: 8px; border-width: 1.5px 0 0 1.5px; }
.reticle.tr { top: 8px; right: 8px; border-width: 1.5px 1.5px 0 0; }
.reticle.bl { bottom: 8px; left: 8px; border-width: 0 0 1.5px 1.5px; }
.reticle.br { bottom: 8px; right: 8px; border-width: 0 1.5px 1.5px 0; }

.badge {
  position: absolute;
  top: 14px;
  z-index: 6;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--text-main);
  backdrop-filter: blur(10px);
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.14);
  pointer-events: none;
  clip-path: polygon(0 0, calc(100% - 7px) 0, 100% 7px, 100% 100%, 7px 100%, 0 calc(100% - 7px));
}

.badge-left {
  left: 16px;
  background: var(--bg-dock);
  border: 1px solid var(--border-strong);
}

.badge-right {
  right: 16px;
  background: var(--bg-dock);
  border: 1px solid var(--accent-sonar);
}

.b-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}
.b-dot.orig { background: var(--text-dim); }
.b-dot.enh { background: var(--accent-sonar); box-shadow: 0 0 6px var(--accent-sonar); }

.hold-banner {
  position: absolute;
  top: 14px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 8;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 14px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  background: #0284c7;
  color: #ffffff;
  clip-path: polygon(0 0, calc(100% - 8px) 0, 100% 8px, 100% 100%, 8px 100%, 0 calc(100% - 8px));
}

.hold-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #ffffff;
}

.divider-line {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 1.5px;
  background: linear-gradient(180deg, rgba(2, 132, 199, 0.35), #0284c7 50%, rgba(2, 132, 199, 0.35));
  box-shadow: 0 0 10px rgba(2, 132, 199, 0.65);
  transform: translateX(-50%);
  pointer-events: none;
  z-index: 7;
}

.divider-reticle {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 44px;
  height: 44px;
  filter: drop-shadow(0 4px 12px rgba(0, 0, 0, 0.65));
}

.reticle-svg {
  width: 100%;
  height: 100%;
}

.pct-chip {
  position: absolute;
  top: 14px;
  left: 50%;
  transform: translateX(-50%);
  padding: 2px 7px;
  font-size: 10px;
  font-weight: 700;
  background: var(--bg-dock);
  border: 1px solid var(--accent-sonar);
  color: var(--accent-sonar-strong);
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.14);
}

/* Sonar Sweep Overlay */
.sonar-overlay {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 9;
  overflow: hidden;
}

.sonar-beam {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 120px;
  left: -120px;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(2, 132, 199, 0.12) 60%,
    rgba(2, 132, 199, 0.55) 97%,
    #38bdf8 100%
  );
  animation: sonar-sweep 0.65s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

@keyframes sonar-sweep {
  0% { left: -120px; opacity: 0.95; }
  100% { left: 100%; opacity: 0; }
}

.sonar-rings {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 220px;
  height: 220px;
  transform: translate(-50%, -50%);
}

.ring {
  fill: none;
  stroke: #0284c7;
  stroke-width: 1.5;
  opacity: 0;
  transform-origin: center;
  animation: sonar-pulse 1.2s ease-out infinite;
}

.ring.r2 { animation-delay: 0.25s; }
.ring.r3 { animation-delay: 0.5s; }

@keyframes sonar-pulse {
  0% { transform: scale(0.35); opacity: 0.85; }
  100% { transform: scale(1.25); opacity: 0; }
}
</style>
