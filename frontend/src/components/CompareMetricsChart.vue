<template>
  <div class="compare-charts">
    <div class="chamfer-panel chart-card">
      <div class="tac-heading" style="margin-bottom: 8px">
        <span><span class="code-prefix">// 01</span>无参考质量指标对比（UIQM / UCIQE 越高越好）</span>
      </div>
      <div ref="barEl" class="chart-canvas" />
    </div>
    <div class="chamfer-panel chart-card">
      <div class="tac-heading" style="margin-bottom: 8px">
        <span><span class="code-prefix">// 02</span>多维度综合评估雷达图</span>
      </div>
      <div ref="radarEl" class="chart-canvas" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { useTheme } from '@/composables/useTheme'
import type { EnhanceItem } from '@/types/api'

const props = defineProps<{
  items: EnhanceItem[]
}>()

const { theme } = useTheme()
const barEl = ref<HTMLElement | null>(null)
const radarEl = ref<HTMLElement | null>(null)
let barChart: echarts.ECharts | null = null
let radarChart: echarts.ECharts | null = null

function shortName(name: string): string {
  if (name.includes('Ancuti')) return 'Ancuti 融合'
  if (name.includes('CLAHE')) return '红补+CLAHE'
  if (name.includes('MSRCR')) return 'MSRCR'
  if (name.includes('UDCP')) return 'UDCP 去雾'
  return name.slice(0, 10)
}

function renderCharts() {
  if (!props.items.length) return
  const isDark = theme.value === 'dark'
  const textColor = isDark ? '#cbd5e1' : '#334155'
  const dimColor = isDark ? '#94a3b8' : '#64748b'
  const gridColor = isDark ? 'rgba(255,255,255,0.07)' : 'rgba(15,23,42,0.08)'
  const axisLineColor = isDark ? 'rgba(255,255,255,0.12)' : 'rgba(15,23,42,0.16)'
  const tooltipStyle = {
    backgroundColor: isDark ? '#0f131b' : '#ffffff',
    borderColor: isDark ? 'rgba(255,255,255,0.16)' : 'rgba(15,23,42,0.14)',
    textStyle: { color: isDark ? '#f1f5f9' : '#0f172a', fontSize: 12 },
  }

  const names = props.items.map((i) => shortName(i.algorithm_name))
  const uiqmBefore = props.items[0].metrics.uiqm_before
  const uciqeBefore = props.items[0].metrics.uciqe_before

  if (barEl.value) {
    if (!barChart) barChart = echarts.init(barEl.value)
    const barColor = isDark ? '#38bdf8' : '#0284c7'
    const lineAccent = isDark ? '#f1f5f9' : '#0f172a'
    barChart.setOption(
      {
        backgroundColor: 'transparent',
        color: [barColor, lineAccent],
        tooltip: { trigger: 'axis', ...tooltipStyle },
        legend: { top: 0, textStyle: { color: textColor, fontSize: 11 } },
        grid: { left: 46, right: 46, top: 36, bottom: 28 },
        xAxis: {
          type: 'category',
          data: ['原始输入', ...names],
          axisLine: { lineStyle: { color: axisLineColor } },
          axisTick: { show: false },
          axisLabel: { fontSize: 11, color: textColor, interval: 0 },
        },
        yAxis: [
          {
            type: 'value',
            name: 'UIQM',
            nameTextStyle: { color: dimColor, fontSize: 10 },
            axisLabel: { color: dimColor, fontSize: 10 },
            splitLine: { lineStyle: { color: gridColor } },
          },
          {
            type: 'value',
            name: 'UCIQE',
            min: 0,
            max: 0.7,
            nameTextStyle: { color: dimColor, fontSize: 10 },
            axisLabel: { color: dimColor, fontSize: 10 },
            splitLine: { show: false },
          },
        ],
        series: [
          {
            name: 'UIQM',
            type: 'bar',
            barMaxWidth: 26,
            data: [uiqmBefore, ...props.items.map((i) => i.metrics.uiqm_after)],
            itemStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: isDark ? '#38bdf8' : '#0284c7' },
                { offset: 1, color: isDark ? '#0284c7' : '#0369a1' },
              ]),
              borderRadius: [2, 2, 0, 0],
            },
          },
          {
            name: 'UCIQE',
            type: 'line',
            yAxisIndex: 1,
            smooth: true,
            symbolSize: 8,
            data: [uciqeBefore, ...props.items.map((i) => i.metrics.uciqe_after)],
            lineStyle: { color: lineAccent, width: 2.5 },
            itemStyle: { color: lineAccent, borderColor: isDark ? '#090b0f' : '#ffffff', borderWidth: 1.5 },
          },
        ],
      },
      true
    )
  }

  if (radarEl.value) {
    if (!radarChart) radarChart = echarts.init(radarEl.value)
    const maxUiqm = Math.max(4.2, ...props.items.map((i) => i.metrics.uiqm_after * 1.15))
    const maxMs = Math.max(50, ...props.items.map((i) => i.infer_ms))
    const hasGt = props.items.every((i) => i.metrics.psnr !== null && i.metrics.ssim !== null)

    const indicators = hasGt
      ? [
          { name: 'UIQM', max: Number(maxUiqm.toFixed(1)) },
          { name: 'UCIQE', max: 0.7 },
          { name: 'PSNR', max: 32 },
          { name: 'SSIM', max: 1.0 },
          { name: '速度得分', max: 100 },
        ]
      : [
          { name: 'UIQM', max: Number(maxUiqm.toFixed(1)) },
          { name: 'UCIQE', max: 0.7 },
          { name: '红通道均值', max: 190 },
          { name: '对比度', max: 1.0 },
          { name: '速度得分', max: 100 },
        ]

    const palette = isDark
      ? ['#38bdf8', '#f1f5f9', '#0284c7', '#94a3b8', '#7dd3fc']
      : ['#0284c7', '#0f172a', '#38bdf8', '#64748b', '#0369a1']
    const seriesData = props.items.map((item, idx) => {
      const speedScore = Math.max(
        18,
        Math.min(100, Math.round((1 - item.infer_ms / (maxMs * 1.18)) * 100))
      )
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
        name: shortName(item.algorithm_name),
        value,
        lineStyle: { color: palette[idx % palette.length], width: 2 },
        itemStyle: { color: palette[idx % palette.length] },
        areaStyle: { color: palette[idx % palette.length], opacity: isDark ? 0.12 : 0.1 },
      }
    })

    radarChart.setOption(
      {
        backgroundColor: 'transparent',
        tooltip: tooltipStyle,
        legend: {
          bottom: 0,
          itemWidth: 12,
          itemHeight: 6,
          textStyle: { fontSize: 11, color: textColor },
        },
        radar: {
          center: ['50%', '45%'],
          radius: '62%',
          axisName: { color: textColor, fontSize: 11, fontWeight: 600 },
          splitLine: { lineStyle: { color: gridColor } },
          splitArea: {
            areaStyle: {
              color: isDark
                ? ['rgba(255,255,255,0.015)', 'transparent']
                : ['rgba(15,23,42,0.02)', 'transparent'],
            },
          },
          axisLine: { lineStyle: { color: axisLineColor } },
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
  () => [props.items, theme.value],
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
  gap: 14px;
}

.chart-card {
  padding: 14px 16px;
}

.chart-canvas {
  width: 100%;
  height: 270px;
}

@media (max-width: 980px) {
  .compare-charts {
    grid-template-columns: 1fr;
  }
}
</style>
