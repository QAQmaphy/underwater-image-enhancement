<template>
  <div class="pair-grid">
    <div class="pair-card">
      <div class="pair-label">原图 Original</div>
      <div
        ref="leftWrap"
        class="img-stage"
        @mousemove="onMove($event, leftWrap)"
        @mouseleave="active = false"
      >
        <img :src="beforeUrl" class="stage-img" alt="Original" />
        <div v-if="active" class="loupe" :style="loupeStyle(beforeUrl)" />
      </div>
    </div>

    <div class="pair-card">
      <div class="pair-label pair-label-after">{{ afterLabel }}</div>
      <div
        ref="rightWrap"
        class="img-stage"
        @mousemove="onMove($event, rightWrap)"
        @mouseleave="active = false"
      >
        <img :src="afterUrl" class="stage-img" alt="Enhanced" />
        <div v-if="active" class="loupe" :style="loupeStyle(afterUrl)" />
      </div>
    </div>
  </div>
  <div class="hint-text">提示：将鼠标悬停在任意一侧图像上，即可同步开启 2.5× 局部放大镜检视去雾与纹理细节</div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

withDefaults(
  defineProps<{
    beforeUrl: string
    afterUrl: string
    afterLabel?: string
  }>(),
  {
    afterLabel: '增强后 Enhanced',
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
  const size = 136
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
.pair-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.pair-card {
  background: #071426;
  border-radius: 12px;
  overflow: hidden;
  position: relative;
}

.pair-label {
  position: absolute;
  top: 10px;
  left: 10px;
  z-index: 3;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: #fff;
  background: rgba(15, 23, 42, 0.78);
}

.pair-label-after {
  background: rgba(8, 145, 178, 0.85);
}

.img-stage {
  position: relative;
  width: 100%;
  cursor: crosshair;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stage-img {
  width: 100%;
  max-height: 440px;
  object-fit: cover;
  display: block;
}

.loupe {
  position: absolute;
  border-radius: 50%;
  border: 2px solid #22d3ee;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.55);
  pointer-events: none;
  z-index: 5;
  background-repeat: no-repeat;
}

.hint-text {
  margin-top: 8px;
  font-size: 12px;
  color: #64748b;
  text-align: center;
}

@media (max-width: 900px) {
  .pair-grid {
    grid-template-columns: 1fr;
  }
}
</style>
