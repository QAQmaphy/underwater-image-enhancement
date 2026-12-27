<template>
  <div class="pair-shell">
    <div class="pair-grid">
      <div class="pair-card" :style="{ backgroundColor: backdropColor }">
        <div class="pair-label mono-num">RAW // 原图</div>
        <div
          ref="leftWrap"
          class="img-stage"
          @mousemove="onMove($event, leftWrap)"
          @mouseleave="active = false"
        >
          <img :src="beforeUrl" class="stage-img" alt="Original" />
          <div v-if="active" class="loupe" :style="loupeStyle(beforeUrl)">
            <span class="loupe-tag mono-num">2.5× RAW</span>
          </div>
        </div>
      </div>

      <div class="pair-card" :style="{ backgroundColor: backdropColor }">
        <div class="pair-label pair-label-after mono-num">{{ afterLabel }}</div>
        <div
          ref="rightWrap"
          class="img-stage"
          @mousemove="onMove($event, rightWrap)"
          @mouseleave="active = false"
        >
          <img :src="afterUrl" class="stage-img" alt="Enhanced" />
          <div v-if="active" class="loupe loupe-after" :style="loupeStyle(afterUrl)">
            <span class="loupe-tag mono-num">2.5× ENH</span>
          </div>
        </div>
      </div>
    </div>
    <div class="hint-text mono-num">
      OPTICAL LOUPE // 悬停任意画面同步触发 2.5× 战术放大镜，检视边缘去雾与噪点控制
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

withDefaults(
  defineProps<{
    beforeUrl: string
    afterUrl: string
    afterLabel?: string
    backdropColor?: string
  }>(),
  {
    afterLabel: 'ENHANCED',
    backdropColor: 'var(--bg-sub)',
  }
)

const leftWrap = ref<HTMLElement | null>(null)
const rightWrap = ref<HTMLElement | null>(null)
const active = ref(false)
const relX = ref(0.5)
const relY = ref(0.5)
const boxW = ref(300)
const boxH = ref(200)

function onMove(e: MouseEvent, wrap: HTMLElement | null) {
  if (!wrap) return
  const rect = wrap.getBoundingClientRect()
  if (rect.width <= 0 || rect.height <= 0) return
  relX.value = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
  relY.value = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height))
  boxW.value = rect.width
  boxH.value = rect.height
  active.value = true
}

function loupeStyle(url: string) {
  const size = 148
  const zoom = 2.5
  const left = relX.value * boxW.value - size / 2
  const top = relY.value * boxH.value - size / 2
  const bgPosX = -(relX.value * boxW.value * zoom - size / 2)
  const bgPosY = -(relY.value * boxH.value * zoom - size / 2)
  return {
    left: `${left}px`,
    top: `${top}px`,
    width: `${size}px`,
    height: `${size}px`,
    backgroundImage: `url("${url}")`,
    backgroundSize: `${boxW.value * zoom}px ${boxH.value * zoom}px`,
    backgroundPosition: `${bgPosX}px ${bgPosY}px`,
  }
}
</script>

<style scoped>
.pair-shell {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-bottom: 52px;
}

.pair-grid {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.pair-card {
  border: 1px solid var(--border-hairline);
  overflow: hidden;
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
}

.pair-label {
  position: absolute;
  top: 10px;
  left: 10px;
  z-index: 3;
  padding: 3px 9px;
  font-size: 11px;
  font-weight: 700;
  color: var(--text-main);
  background: var(--bg-dock);
  backdrop-filter: blur(8px);
  border: 1px solid var(--border-strong);
}

.pair-label-after {
  background: var(--accent-signal);
  color: var(--accent-signal-ink);
  border-color: var(--accent-signal-border);
}

.img-stage {
  position: relative;
  width: 100%;
  height: 100%;
  cursor: crosshair;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stage-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.loupe {
  position: absolute;
  border-radius: 50%;
  border: 2px solid #0f172a;
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65), 0 10px 26px rgba(15, 23, 42, 0.45);
  pointer-events: none;
  z-index: 5;
  background-repeat: no-repeat;
}

.loupe::before,
.loupe::after {
  content: '';
  position: absolute;
  background: rgba(2, 132, 199, 0.6);
}
.loupe::before {
  left: 50%;
  top: 6px;
  bottom: 6px;
  width: 1px;
}
.loupe::after {
  top: 50%;
  left: 6px;
  right: 6px;
  height: 1px;
}

.loupe-after {
  border-color: #0284c7;
}

.loupe-tag {
  position: absolute;
  bottom: 6px;
  left: 50%;
  transform: translateX(-50%);
  padding: 1px 6px;
  font-size: 9px;
  font-weight: 700;
  background: rgba(15, 23, 42, 0.88);
  color: #ffffff;
  border: 1px solid rgba(255, 255, 255, 0.25);
}

.loupe-after .loupe-tag {
  background: #0284c7;
  color: #ffffff;
  border-color: #0284c7;
}

.hint-text {
  font-size: 11px;
  color: var(--text-dim);
  text-align: center;
  letter-spacing: 0.04em;
}

@media (max-width: 900px) {
  .pair-grid {
    grid-template-columns: 1fr;
  }
}
</style>
