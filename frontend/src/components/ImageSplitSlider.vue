<template>
  <div
    ref="containerRef"
    class="split-container"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
  >
    <img :src="afterUrl" class="split-img" :alt="afterLabel" draggable="false" />
    <div class="split-before-wrap" :style="{ clipPath: `inset(0 ${100 - percent}% 0 0)` }">
      <img :src="beforeUrl" class="split-img" :alt="beforeLabel" draggable="false" />
    </div>

    <span class="badge badge-left">{{ beforeLabel }}</span>
    <span class="badge badge-right">{{ afterLabel }}</span>

    <div class="divider-line" :style="{ left: `${percent}%` }">
      <div class="divider-knob">
        <span>⇄</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

withDefaults(
  defineProps<{
    beforeUrl: string
    afterUrl: string
    beforeLabel?: string
    afterLabel?: string
  }>(),
  {
    beforeLabel: '原图 Original',
    afterLabel: '增强后 Enhanced',
  }
)

const containerRef = ref<HTMLElement | null>(null)
const percent = ref(50)
const dragging = ref(false)

function updateFromClientX(clientX: number) {
  const el = containerRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return
  const ratio = ((clientX - rect.left) / rect.width) * 100
  percent.value = Math.max(0, Math.min(100, ratio))
}

function onPointerDown(e: PointerEvent) {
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
  border-radius: 12px;
  overflow: hidden;
  background: #071426;
  user-select: none;
  touch-action: none;
  cursor: ew-resize;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 320px;
  max-height: 520px;
}

.split-img {
  display: block;
  width: 100%;
  max-height: 520px;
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

.badge {
  position: absolute;
  top: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: #fff;
  backdrop-filter: blur(8px);
  pointer-events: none;
}

.badge-left {
  left: 12px;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.16);
}

.badge-right {
  right: 12px;
  background: rgba(8, 145, 178, 0.84);
  border: 1px solid rgba(165, 243, 252, 0.35);
}

.divider-line {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: #22d3ee;
  box-shadow: 0 0 12px rgba(34, 211, 238, 0.85);
  transform: translateX(-50%);
  pointer-events: none;
}

.divider-knob {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: #0891b2;
  border: 2px solid #cffafe;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 700;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
}
</style>
