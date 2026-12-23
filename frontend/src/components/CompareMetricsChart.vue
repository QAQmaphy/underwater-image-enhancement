<template>
  <div class="compare-charts">
    <div class="chart-card">
      <div class="chart-title">无参考质量指标对比（UIQM / UCIQE 越高越好）</div>
      <div ref="barEl" class="chart-canvas" />
    </div>
    <div class="chart-card">
      <div class="chart-title">多维度综合评估雷达图</div>
      <div ref="radarEl" class="chart-canvas" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EnhanceItem } from '@/types/api'

const props = defineProps<{
  items: EnhanceItem[]
}>()

const barEl = ref<HTMLElement | null>(null)
const radarEl = ref<HTMLElement | null>(null)
let barChart: echarts.ECharts | null = null
let radarChart: echarts.ECharts | null = null

function renderCharts() {
  if (!props.items.length) return
  const names = props.items.map((i) => i.algorithm_name)
  const uiqmBefore = props.items[0].metrics.uiqm_before
  const uciqeBefore = props.items[0].metrics.uciqe_before

  if (barEl.value) {
    if (!barChart) barChart = echarts.init(barEl.value)
    barChart.setOption(
      {
        tooltip: { trigger: 'axis' },
        legend: { top: 0 },
        grid: { left: 48, right: 48, top: 38, bottom: 38 },
        xAxis: {
          type: 'category',
          data: ['原始输入', ...names],
          axisLabel: { fontSize: 11, interval: 0, rotate: 10 },
        },
        yAxis: [
          { type: 'value', name: 'UIQM', splitLine: { lineStyle: { color: '#eef2f6' } } },
          { type: 'value', name: 'UCIQE', min: 0, max: 1 },
        ],
        series: [
          {
            name: 'UIQM',
            type: 'bar',
            barMaxWidth: 28,
            data: [uiqmBefore, ...props.items.map((i) => i.metrics.uiqm_after)],
            itemStyle: { color: '#0891b2', borderRadius: [6, 6, 0, 0] },
          },
          {
            name: 'UCIQE',
            type: 'line',
            yAxisIndex: 1,
            smooth: true,
            symbolSize: 8,
            data: [uciqeBefore, ...props.items.map((i) => i.metrics.uciqe_after)],
            lineStyle: { color: '#f59e0b', width: 3 },
            itemStyle: { color: '#f59e0b' },
          },
        ],
      },
      true
    )
  }

  if (radarEl.value) {
    if (!radarChart) radarChart = echarts.init(radarEl.value)
    const maxUiqm = Math.max(4.5, ...props.items.map((i) => i.metrics.uiqm_after * 1.15))
    const maxMs = Math.max(50, ...props.items.map((i) => i.infer_ms))
    const hasGt = props.items.every((i) => i.metrics.psnr !== null && i.metrics.ssim !== null)

    const indicators = hasGt
      ? [
          { name: 'UIQM', max: Number(maxUiqm.toFixed(1)) },
          { name: 'UCIQE', max: 0.9 },
          { name: 'PSNR', max: 35 },
          { name: 'SSIM', max: 1.0 },
          { name: '速度得分', max: 100 },
        ]
      : [
          { name: 'UIQM', max: Number(maxUiqm.toFixed(1)) },
          { name: 'UCIQE', max: 0.9 },
          { name: '红通道均值', max: 200 },
          { name: '对比度 UIConM', max: 1.0 },
          { name: '速度得分', max: 100 },
        ]

    const palette = ['#0891b2', '#6366f1', '#10b981', '#f59e0b', '#ec4899']
    const seriesData = props.items.map((item, idx) => {
      const speedScore = Math.max(15, Math.min(100, Math.round((1 - item.infer_ms / (maxMs * 1.15)) * 100)))
      const value = hasGt
        ? [
            Math.max(0, item.metrics.uiqm_after),
            Math.max(0, item.metrics.uciqe_after),
            Math.max(0, item.metrics.psnr ?? 0),
            Math.max(0, item.metrics.ssim ?? 0),
            speedScore,
          ]
        : [
            Math.max(0, item.metrics.uiqm_after),
            Math.max(0, item.metrics.uciqe_after),
            item.metrics.histogram_after.mean_r,
            Math.max(0, item.metrics.uiqm_detail_after?.uiconm ?? 0.3),
            speedScore,
          ]
      return {
        name: item.algorithm_name,
        value,
        lineStyle: { color: palette[idx % palette.length], width: 2 },
        itemStyle: { color: palette[idx % palette.length] },
        areaStyle: { opacity: 0.1 },
      }
    })

    radarChart.setOption(
      {
        tooltip: {},
        legend: { bottom: 0, textStyle: { fontSize: 11 } },
        radar: {
          center: ['50%', '46%'],
          radius: '62%',
          indicator: indicators,
        },
        series: [{ type: 'radar', data: seriesData }],
      },
      true
    )
  }
}

function onResize() {
  requestAnimationFrame(() => {
    barChart?.resize()
    radarChart?.resize()
  })
}

onMounted(() => {
  renderCharts()
  window.addEventListener('resize', onResize)
})

watch(
  () => props.items,
  () => renderCharts(),
  { deep: true }
)

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  barChart?.dispose()
  radarChart?.dispose()
})
</script>

<style scoped>
.compare-charts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.chart-card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 14px 16px;
}

.chart-title {
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
  margin-bottom: 8px;
}

.chart-canvas {
  width: 100%;
  height: 290px;
}

@media (max-width: 980px) {
  .compare-charts {
    grid-template-columns: 1fr;
  }
}
</style>
