<template>
  <div class="scope-wrap" :class="{ compact }">
    <div class="scope-head">
      <div class="scope-title-row">
        <span class="scope-title">{{ title }}</span>
        <div v-if="compact" class="scope-tabs">
          <button
            type="button"
            class="scope-tab"
            :class="{ active: compactMode === 'after' }"
            @click="compactMode = 'after'"
          >
            增强后
          </button>
          <button
            type="button"
            class="scope-tab"
            :class="{ active: compactMode === 'before' }"
            @click="compactMode = 'before'"
          >
            原图
          </button>
        </div>
      </div>
      <div class="mean-pills mono-num">
        <span class="pill pill-r">R {{ before.mean_r }}→<b>{{ after.mean_r }}</b></span>
        <span class="pill pill-g">G {{ before.mean_g }}→<b>{{ after.mean_g }}</b></span>
        <span class="pill pill-b">B {{ before.mean_b }}→<b>{{ after.mean_b }}</b></span>
      </div>
    </div>

    <div v-if="compact" class="scope-box compact-box">
      <div ref="singleEl" class="chart-canvas compact-canvas" />
    </div>

    <div v-else class="charts-row">
      <div class="scope-box">
        <div class="chart-cap mono-num">RAW // 增强前 RGB 通道分布</div>
        <div ref="beforeEl" class="chart-canvas" />
      </div>
      <div class="scope-box">
        <div class="chart-cap cap-after mono-num">ENHANCED // 增强后 RGB 通道分布</div>
        <div ref="afterEl" class="chart-canvas" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { useTheme } from '@/composables/useTheme'
import type { HistogramData } from '@/types/api'

const props = withDefaults(
  defineProps<{
    before: HistogramData
    after: HistogramData
    title?: string
    compact?: boolean
  }>(),
  {
    title: 'RGB 通道示波器',
    compact: false,
  }
)

const { theme } = useTheme()
const compactMode = ref<'after' | 'before'>('after')
const singleEl = ref<HTMLElement | null>(null)
const beforeEl = ref<HTMLElement | null>(null)
const afterEl = ref<HTMLElement | null>(null)
let chartSingle: echarts.ECharts | null = null
let chartBefore: echarts.ECharts | null = null
let chartAfter: echarts.ECharts | null = null

function buildOption(hist: HistogramData, isCompact: boolean): echarts.EChartsOption {
  const isDark = theme.value === 'dark'
  const tickStep = Math.max(1, Math.floor((hist.bins.length - 1) / 4))
  return {
    backgroundColor: 'transparent',
    color: ['#ef4444', '#10b981', '#0284c7'],
    tooltip: {
      trigger: 'axis',
      backgroundColor: isDark ? '#0f131b' : '#ffffff',
      borderColor: isDark ? 'rgba(255,255,255,0.14)' : 'rgba(15,23,42,0.14)',
      textStyle: { color: isDark ? '#f1f5f9' : '#0f172a', fontSize: 11 },
    },
    legend: {
      top: 0,
      right: 4,
      itemWidth: 10,
      itemHeight: 6,
      textStyle: { fontSize: 10, color: isDark ? '#94a3b8' : '#475569' },
    },
    grid: {
      left: isCompact ? 30 : 38,
      right: 8,
      top: isCompact ? 22 : 26,
      bottom: isCompact ? 18 : 22,
    },
    xAxis: {
      type: 'category',
      data: hist.bins,
      boundaryGap: false,
      axisLine: { lineStyle: { color: isDark ? 'rgba(255,255,255,0.12)' : 'rgba(15,23,42,0.15)' } },
      axisTick: { show: false },
      axisLabel: {
        fontSize: 10,
        color: isDark ? '#64748b' : '#64748b',
        interval: (index: number) =>
          index === 0 || index === hist.bins.length - 1 || index % tickStep === 0,
      },
    },
    yAxis: {
      type: 'value',
      splitNumber: 3,
      axisLabel: { fontSize: 9, color: '#64748b', formatter: '{value}%' },
      splitLine: { lineStyle: { color: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(15,23,42,0.07)' } },
    },
    series: [
      {
        name: 'R 通道',
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: hist.r,
        itemStyle: { color: '#ef4444' },
        lineStyle: { color: '#ef4444', width: 1.8 },
        areaStyle: { color: isDark ? 'rgba(239, 68, 68, 0.22)' : 'rgba(239, 68, 68, 0.14)' },
      },
      {
        name: 'G 通道',
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: hist.g,
        itemStyle: { color: '#10b981' },
        lineStyle: { color: '#10b981', width: 1.8 },
        areaStyle: { color: isDark ? 'rgba(16, 185, 129, 0.18)' : 'rgba(16, 185, 129, 0.13)' },
      },
      {
        name: 'B 通道',
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: hist.b,
        itemStyle: { color: '#0284c7' },
        lineStyle: { color: '#0284c7', width: 1.8 },
        areaStyle: { color: isDark ? 'rgba(56, 189, 248, 0.20)' : 'rgba(2, 132, 199, 0.14)' },
      },
    ],
  }
}

function renderCharts() {
  if (props.compact) {
    if (singleEl.value) {
      if (!chartSingle) chartSingle = echarts.init(singleEl.value)
      const src = compactMode.value === 'after' ? props.after : props.before
      chartSingle.setOption(buildOption(src, true), true)
    }
    return
  }

  if (beforeEl.value) {
    if (!chartBefore) chartBefore = echarts.init(beforeEl.value)
    chartBefore.setOption(buildOption(props.before, false), true)
  }
  if (afterEl.value) {
    if (!chartAfter) chartAfter = echarts.init(afterEl.value)
    chartAfter.setOption(buildOption(props.after, false), true)
  }
}

function onResize() {
  requestAnimationFrame(() => {
    chartSingle?.resize()
    chartBefore?.resize()
    chartAfter?.resize()
  })
}

onMounted(() => {
  nextTick(renderCharts)
  window.addEventListener('resize', onResize)
})

watch(
  () => [props.before, props.after, compactMode.value, props.compact, theme.value],
  () => nextTick(renderCharts),
  { deep: true }
)

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  chartSingle?.dispose()
  chartBefore?.dispose()
  chartAfter?.dispose()
})
</script>

<style scoped>
.scope-wrap {
  width: 100%;
}

.scope-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.compact .scope-head {
  flex-direction: column;
  align-items: stretch;
  gap: 6px;
}

.scope-title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.scope-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-main);
  letter-spacing: 0.03em;
}

.scope-tabs {
  display: inline-flex;
  border: 1px solid var(--border-strong);
  background: var(--bg-sub);
}

.scope-tab {
  border: none;
  background: transparent;
  color: var(--text-dim);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  cursor: pointer;
}

.scope-tab.active {
  background: var(--accent-sonar-dim);
  color: var(--accent-sonar-strong);
  font-weight: 700;
}

.mean-pills {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.pill {
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 2px;
  border: 1px solid transparent;
}

.pill-r {
  background: rgba(239, 68, 68, 0.1);
  border-color: rgba(239, 68, 68, 0.28);
  color: #dc2626;
}

.pill-g {
  background: rgba(16, 185, 129, 0.1);
  border-color: rgba(16, 185, 129, 0.28);
  color: #059669;
}

.pill-b {
  background: rgba(2, 132, 199, 0.1);
  border-color: rgba(2, 132, 199, 0.28);
  color: #0284c7;
}

:global([data-theme='dark']) .pill-r { color: #fda4af; }
:global([data-theme='dark']) .pill-g { color: #6ee7b7; }
:global([data-theme='dark']) .pill-b { color: #7dd3fc; }

.charts-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.scope-box {
  border: 1px solid var(--border-hairline);
  padding: 8px 10px;
  background: var(--bg-sub);
}

.compact-box {
  padding: 6px 8px;
}

.chart-cap {
  font-size: 10px;
  font-weight: 700;
  color: var(--text-secondary);
  letter-spacing: 0.06em;
  margin-bottom: 4px;
}

.cap-after {
  color: var(--accent-sonar-strong);
}

.chart-canvas {
  width: 100%;
  height: 195px;
}

.compact-canvas {
  height: 122px;
}

@media (max-width: 900px) {
  .charts-row {
    grid-template-columns: 1fr;
  }
}
</style>
