<template>
  <div class="hist-wrapper">
    <div class="hist-header">
      <div class="hist-title">{{ title }}</div>
      <div class="mean-pills">
        <span class="pill pill-r">R 均值: {{ before.mean_r }} → <b>{{ after.mean_r }}</b></span>
        <span class="pill pill-g">G 均值: {{ before.mean_g }} → <b>{{ after.mean_g }}</b></span>
        <span class="pill pill-b">B 均值: {{ before.mean_b }} → <b>{{ after.mean_b }}</b></span>
      </div>
    </div>
    <div class="charts-row">
      <div class="chart-box">
        <div class="chart-cap">增强前 RGB 通道分布</div>
        <div ref="beforeEl" class="chart-canvas" />
      </div>
      <div class="chart-box">
        <div class="chart-cap">增强后 RGB 通道分布</div>
        <div ref="afterEl" class="chart-canvas" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { HistogramData } from '@/types/api'

const props = withDefaults(
  defineProps<{
    before: HistogramData
    after: HistogramData
    title?: string
  }>(),
  {
    title: 'RGB 三通道直方图对比（直观观察红通道恢复与色偏校正）',
  }
)

const beforeEl = ref<HTMLElement | null>(null)
const afterEl = ref<HTMLElement | null>(null)
let chartBefore: echarts.ECharts | null = null
let chartAfter: echarts.ECharts | null = null

function buildOption(hist: HistogramData): echarts.EChartsOption {
  return {
    tooltip: { trigger: 'axis' },
    legend: { top: 0, right: 8, textStyle: { fontSize: 11 } },
    grid: { left: 38, right: 12, top: 28, bottom: 24 },
    xAxis: {
      type: 'category',
      data: hist.bins,
      boundaryGap: false,
      axisLabel: { fontSize: 10, color: '#64748b' },
    },
    yAxis: {
      type: 'value',
      axisLabel: { fontSize: 10, color: '#64748b', formatter: '{value}%' },
      splitLine: { lineStyle: { color: '#eef2f6' } },
    },
    series: [
      {
        name: 'R 通道',
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: hist.r,
        lineStyle: { color: '#ef4444', width: 2 },
        areaStyle: { color: 'rgba(239, 68, 68, 0.16)' },
      },
      {
        name: 'G 通道',
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: hist.g,
        lineStyle: { color: '#10b981', width: 2 },
        areaStyle: { color: 'rgba(16, 185, 129, 0.14)' },
      },
      {
        name: 'B 通道',
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: hist.b,
        lineStyle: { color: '#3b82f6', width: 2 },
        areaStyle: { color: 'rgba(59, 130, 246, 0.16)' },
      },
    ],
  }
}

function renderCharts() {
  if (beforeEl.value) {
    if (!chartBefore) chartBefore = echarts.init(beforeEl.value)
    chartBefore.setOption(buildOption(props.before), true)
  }
  if (afterEl.value) {
    if (!chartAfter) chartAfter = echarts.init(afterEl.value)
    chartAfter.setOption(buildOption(props.after), true)
  }
}

function onResize() {
  requestAnimationFrame(() => {
    chartBefore?.resize()
    chartAfter?.resize()
  })
}

onMounted(() => {
  renderCharts()
  window.addEventListener('resize', onResize)
})

watch(
  () => [props.before, props.after],
  () => renderCharts(),
  { deep: true }
)

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  chartBefore?.dispose()
  chartAfter?.dispose()
})
</script>

<style scoped>
.hist-wrapper {
  width: 100%;
}

.hist-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}

.hist-title {
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
}

.mean-pills {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.pill {
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 999px;
  font-variant-numeric: tabular-nums;
}

.pill-r {
  background: #fef2f2;
  color: #b91c1c;
}

.pill-g {
  background: #ecfdf5;
  color: #047857;
}

.pill-b {
  background: #eff6ff;
  color: #1d4ed8;
}

.charts-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.chart-box {
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 12px;
  background: #fafcff;
}

.chart-cap {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
  margin-bottom: 4px;
}

.chart-canvas {
  width: 100%;
  height: 210px;
}

@media (max-width: 900px) {
  .charts-row {
    grid-template-columns: 1fr;
  }
}
</style>
