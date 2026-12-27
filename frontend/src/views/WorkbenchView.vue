<template>
  <div class="studio-layout">
    <!-- 主画布舞台列 (占屏 ~74%, Canvas-First 零滚动) -->
    <section class="canvas-column">
      <!-- 顶部精简输入源条 (42px) -->
      <div class="source-bar">
        <div class="source-left">
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onFileSelected"
          >
            <button type="button" class="btn-ghost source-btn">
              <el-icon><Upload /></el-icon>
              <span>上传图片</span>
            </button>
          </el-upload>

          <button type="button" class="btn-ghost source-btn ds-btn" @click="pickerOpen = true">
            <el-icon><Collection /></el-icon>
            <span>测试图库 ({{ totalDatasetImages }})</span>
          </button>
        </div>

        <div class="source-right">
          <label
            v-if="!uploadedFile && (selectedSampleId || selectedDatasetItem?.has_gt)"
            class="gt-toggle"
            title="使用配套参考真值 GT 同步计算 PSNR / SSIM"
          >
            <input v-model="useSampleGt" type="checkbox" @change="runEnhance(false)" />
            <span class="mono-num">GT 真值</span>
          </label>

          <el-upload
            v-if="uploadedFile"
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onGtSelected"
          >
            <button type="button" class="btn-ghost source-btn">
              <span>{{ gtFile ? '已载 GT' : '+ GT 参考' }}</span>
            </button>
          </el-upload>

          <div v-if="result" class="meta-readout mono-num">
            <span class="meta-name" :title="activeSourceLabel">{{ activeSourceLabel }}</span>
            <span class="meta-dim">{{ result.width }}×{{ result.height }}</span>
            <span class="meta-ms">{{ result.infer_ms }}ms</span>
          </div>
        </div>
      </div>

      <!-- 核心光学视口区 (占满剩余垂直高度) -->
      <div
        v-loading="loading"
        element-loading-text="SONAR ENHANCING // 正在增强与评估..."
        class="optical-stage"
      >
        <template v-if="result">
          <ImageSplitSlider
            v-if="viewMode === 'split'"
            :before-url="result.input_url"
            :after-url="result.output_url"
            :after-label="result.algorithm_name"
            :hold-original="holdOriginal"
            :scanning="loading"
          />
          <ImageMagnifierPair
            v-else-if="viewMode === 'pair'"
            :before-url="result.input_url"
            :after-url="result.output_url"
            :after-label="result.algorithm_name"
          />
          <div v-else class="single-after-box">
            <img :src="holdOriginal ? result.input_url : result.output_url" :alt="result.algorithm_name" />
          </div>
        </template>
        <el-empty v-else description="请选择水下图片或点击快捷测试图库开始增强" />

        <!-- 底部悬浮毛玻璃控制 Dock -->
        <div v-if="result" class="floating-dock">
          <div class="dock-group">
            <button
              type="button"
              class="dock-btn"
              :class="{ active: viewMode === 'split' }"
              @click="viewMode = 'split'"
            >
              卷帘分屏
            </button>
            <button
              type="button"
              class="dock-btn"
              :class="{ active: viewMode === 'pair' }"
              @click="viewMode = 'pair'"
            >
              并排放大镜
            </button>
            <button
              type="button"
              class="dock-btn"
              :class="{ active: viewMode === 'after' }"
              @click="viewMode = 'after'"
            >
              仅看结果
            </button>
          </div>

          <span class="dock-sep" />

          <button
            type="button"
            class="dock-btn mono-num"
            :class="{ active: holdOriginal }"
            title="按住键盘 Space 键瞬看原图"
            @pointerdown="holdOriginal = true"
            @pointerup="holdOriginal = false"
            @pointerleave="holdOriginal = false"
          >
            SPACE 原图
          </button>

          <button type="button" class="dock-btn dock-dl" @click="downloadEnhanced">
            <el-icon><Download /></el-icon>
            <span>下载</span>
          </button>
        </div>
      </div>

      <!-- 底部紧凑遥测指标带 + 水深 RGB 光谱恢复条 -->
      <div v-if="result" class="telemetry-strip">
        <div class="kpi-tile">
          <div class="kpi-head">
            <span class="kpi-label">UIQM 质量</span>
            <span
              class="kpi-delta mono-num"
              :class="result.metrics.uiqm_delta >= 0 ? 'pos' : 'neg'"
            >
              {{ result.metrics.uiqm_delta >= 0 ? '+' : '' }}{{ result.metrics.uiqm_delta.toFixed(3) }}
            </span>
          </div>
          <div class="kpi-val mono-num">{{ result.metrics.uiqm_after.toFixed(3) }}</div>
          <div class="kpi-sub mono-num">RAW {{ result.metrics.uiqm_before.toFixed(3) }}</div>
        </div>

        <div class="kpi-tile">
          <div class="kpi-head">
            <span class="kpi-label">UCIQE 色彩</span>
            <span
              class="kpi-delta mono-num"
              :class="result.metrics.uciqe_delta >= 0 ? 'pos' : 'neg'"
            >
              {{ result.metrics.uciqe_delta >= 0 ? '+' : '' }}{{ result.metrics.uciqe_delta.toFixed(4) }}
            </span>
          </div>
          <div class="kpi-val mono-num">{{ result.metrics.uciqe_after.toFixed(4) }}</div>
          <div class="kpi-sub mono-num">RAW {{ result.metrics.uciqe_before.toFixed(4) }}</div>
        </div>

        <div class="kpi-tile">
          <div class="kpi-head">
            <span class="kpi-label">PSNR 信噪比</span>
            <span class="kpi-badge mono-num">GT</span>
          </div>
          <div class="kpi-val mono-num">
            {{ result.metrics.psnr !== null ? `${result.metrics.psnr.toFixed(2)} dB` : '--' }}
          </div>
          <div class="kpi-sub mono-num">
            {{ result.metrics.psnr !== null ? '有参考像素保真' : '启用 GT 后计算' }}
          </div>
        </div>

        <div class="kpi-tile">
          <div class="kpi-head">
            <span class="kpi-label">SSIM 相似性</span>
            <span class="kpi-badge mono-num">GT</span>
          </div>
          <div class="kpi-val mono-num">
            {{ result.metrics.ssim !== null ? result.metrics.ssim.toFixed(4) : '--' }}
          </div>
          <div class="kpi-sub mono-num">
            {{ result.metrics.ssim !== null ? '越近 1.00 越佳' : '启用 GT 后计算' }}
          </div>
        </div>

        <!-- 深海 RGB 光谱通道衰减恢复指示条 -->
        <div class="kpi-tile spectrum-tile">
          <div class="kpi-head">
            <span class="kpi-label">光谱通道恢复</span>
            <span class="kpi-badge mono-num">RGB</span>
          </div>
          <div class="spec-bars">
            <div class="spec-row">
              <span class="sp-ch r mono-num">R</span>
              <div class="sp-track">
                <div class="sp-before" :style="{ width: `${pct255(result.metrics.histogram_before.mean_r)}%` }" />
                <div class="sp-after r" :style="{ width: `${pct255(result.metrics.histogram_after.mean_r)}%` }" />
              </div>
              <span class="sp-num mono-num">{{ Math.round(result.metrics.histogram_after.mean_r) }}</span>
            </div>
            <div class="spec-row">
              <span class="sp-ch g mono-num">G</span>
              <div class="sp-track">
                <div class="sp-before" :style="{ width: `${pct255(result.metrics.histogram_before.mean_g)}%` }" />
                <div class="sp-after g" :style="{ width: `${pct255(result.metrics.histogram_after.mean_g)}%` }" />
              </div>
              <span class="sp-num mono-num">{{ Math.round(result.metrics.histogram_after.mean_g) }}</span>
            </div>
            <div class="spec-row">
              <span class="sp-ch b mono-num">B</span>
              <div class="sp-track">
                <div class="sp-before" :style="{ width: `${pct255(result.metrics.histogram_before.mean_b)}%` }" />
                <div class="sp-after b" :style="{ width: `${pct255(result.metrics.histogram_after.mean_b)}%` }" />
              </div>
              <span class="sp-num mono-num">{{ Math.round(result.metrics.histogram_after.mean_b) }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 右侧精密控制与示波器 Inspector (356px，一屏免滚动！) -->
    <aside class="inspector-panel chamfer-panel">
      <!-- 01. 常驻发光 RGB 示波器 -->
      <div class="insp-section">
        <div class="tac-heading">
          <span><span class="code-prefix">// 01</span>RGB_SCOPE 色彩示波器</span>
        </div>
        <div v-if="result" style="margin-top: 8px">
          <RgbHistogramChart
            :before="result.metrics.histogram_before"
            :after="result.metrics.histogram_after"
            title="实时三通道像素分布"
            compact
          />
        </div>
        <div v-else class="scope-placeholder mono-num">AWAITING SIGNAL...</div>
      </div>

      <!-- 02. 2×2 战术算法矩阵（单点直切，无需下拉框） -->
      <div class="insp-section">
        <div class="tac-heading">
          <span><span class="code-prefix">// 02</span>ALGORITHM 增强内核</span>
          <el-popover v-if="currentAlgo" placement="left" :width="300" trigger="hover">
            <template #reference>
              <button type="button" class="info-chip mono-num">? 原理</button>
            </template>
            <div class="algo-tip">
              <div class="algo-tip-title">{{ currentAlgo.name }}</div>
              <div class="algo-tip-sub">{{ currentAlgo.subcategory }}</div>
              <p>{{ currentAlgo.principle }}</p>
            </div>
          </el-popover>
        </div>

        <div class="algo-grid">
          <button
            v-for="algo in traditionalAlgos"
            :key="algo.code"
            type="button"
            class="algo-card-btn"
            :class="{ active: selectedAlgoCode === algo.code }"
            @click="selectAlgo(algo.code)"
          >
            <span class="algo-code mono-num">{{ shortAlgoTag(algo.code) }}</span>
            <span class="algo-title">{{ shortAlgoName(algo.code, algo.name) }}</span>
          </button>
        </div>

        <div class="dl-slot-strip mono-num" title="策略模式已预留 PyTorch / ONNX 模型接入基类">
          <span class="dl-dot" />
          <span>DL_PLUGIN_SLOT // 预留 PyTorch/ONNX 扩展位</span>
        </div>
      </div>

      <!-- 03. 实时精密参数滑块（全部一屏可见！） -->
      <div class="insp-section params-section">
        <div class="tac-heading">
          <span><span class="code-prefix">// 03</span>PRECISION_PARAMS 参数微调</span>
          <div class="param-tools">
            <label class="live-check">
              <input v-model="livePreview" type="checkbox" />
              <span>实时</span>
            </label>
            <button type="button" class="reset-link" @click="resetParams">复位</button>
          </div>
        </div>

        <div class="param-list">
          <div class="param-row">
            <div class="param-head">
              <span>增强融合强度 α</span>
              <span class="param-val mono-num">{{ alpha.toFixed(2) }}</span>
            </div>
            <el-slider
              v-model="alpha"
              :min="0"
              :max="1"
              :step="0.05"
              :show-tooltip="false"
              @input="scheduleLivePreview"
            />
          </div>

          <div v-for="spec in currentAlgo?.params || []" :key="spec.name" class="param-row">
            <div class="param-head">
              <el-tooltip :content="spec.description" placement="left">
                <span class="param-label-help">{{ spec.label }}</span>
              </el-tooltip>
              <span class="param-val mono-num">{{ paramValues[spec.name] }}</span>
            </div>
            <el-slider
              v-model="paramValues[spec.name]"
              :min="spec.min"
              :max="spec.max"
              :step="spec.step"
              :show-tooltip="false"
              @input="scheduleLivePreview"
            />
          </div>
        </div>
      </div>

      <!-- 底部固定信号黄执行保存按钮 -->
      <div class="insp-footer">
        <button
          type="button"
          class="btn-signal exec-btn"
          :disabled="loading"
          @click="runEnhance(true)"
        >
          <el-icon><CaretRight /></el-icon>
          <span>{{ loading ? '正在计算增强...' : 'EXECUTE // 增强并保存至档案' }}</span>
        </button>
      </div>
    </aside>

    <DatasetPickerDialog v-model="pickerOpen" @select="onDatasetSelected" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, type UploadFile } from 'element-plus'
import { CaretRight, Collection, Download, Upload } from '@element-plus/icons-vue'
import { enhanceSingle, fetchAlgorithms, fetchDatasets, fetchSamples } from '@/api/client'
import DatasetPickerDialog from '@/components/DatasetPickerDialog.vue'
import ImageMagnifierPair from '@/components/ImageMagnifierPair.vue'
import ImageSplitSlider from '@/components/ImageSplitSlider.vue'
import RgbHistogramChart from '@/components/RgbHistogramChart.vue'
import type { AlgorithmInfo, DatasetImageItem, EnhanceItem, SampleImageInfo } from '@/types/api'

const algorithms = ref<AlgorithmInfo[]>([])
const samples = ref<SampleImageInfo[]>([])
const totalDatasetImages = ref(195)
const pickerOpen = ref(false)
const selectedDatasetItem = ref<DatasetImageItem | null>(null)
const selectedAlgoCode = ref('ancuti_fusion')
const selectedSampleId = ref<string | null>(null)
const uploadedFile = ref<File | null>(null)
const gtFile = ref<File | null>(null)
const useSampleGt = ref(true)
const alpha = ref(1.0)
const livePreview = ref(true)
const viewMode = ref<'split' | 'pair' | 'after'>('split')
const holdOriginal = ref(false)
const paramValues = reactive<Record<string, number>>({})
const loading = ref(false)
const result = ref<EnhanceItem | null>(null)

let debounceTimer: ReturnType<typeof setTimeout> | null = null

const traditionalAlgos = computed(() =>
  algorithms.value.filter((a) => a.available)
)

const currentAlgo = computed(() =>
  algorithms.value.find((a) => a.code === selectedAlgoCode.value)
)

const activeSourceLabel = computed(() => {
  if (uploadedFile.value) return uploadedFile.value.name
  if (selectedDatasetItem.value) return selectedDatasetItem.value.filename
  const s = samples.value.find((item) => item.id === selectedSampleId.value)
  return s ? s.scene_type : ''
})

function pct255(val: number): number {
  return Math.max(2, Math.min(100, (val / 255) * 100))
}

function shortAlgoTag(code: string): string {
  return (
    {
      ancuti_fusion: 'A-01 // FUSION',
      clahe_wb: 'A-02 // CLAHE',
      msrcr: 'A-03 // RETINEX',
      udcp: 'A-04 // UDCP',
    }[code] || code.toUpperCase()
  )
}

function shortAlgoName(code: string, fallback: string): string {
  return (
    {
      ancuti_fusion: 'Ancuti 金字塔融合',
      clahe_wb: '红通道补偿+CLAHE',
      msrcr: 'MSRCR Retinex',
      udcp: 'UDCP 暗通道去雾',
    }[code] || fallback
  )
}

function syncDefaultParams() {
  Object.keys(paramValues).forEach((k) => delete paramValues[k])
  currentAlgo.value?.params.forEach((p) => {
    paramValues[p.name] = p.default
  })
}

function hasActiveSource(): boolean {
  return Boolean(uploadedFile.value || selectedDatasetItem.value || selectedSampleId.value)
}

function selectAlgo(code: string) {
  if (selectedAlgoCode.value === code) return
  selectedAlgoCode.value = code
  syncDefaultParams()
  if (hasActiveSource()) {
    runEnhance(false)
  }
}

function resetParams() {
  alpha.value = 1.0
  syncDefaultParams()
  if (hasActiveSource()) {
    runEnhance(false)
  }
}

function onDatasetSelected(item: DatasetImageItem) {
  uploadedFile.value = null
  gtFile.value = null
  selectedSampleId.value = null
  selectedDatasetItem.value = item
  runEnhance(true)
}

function onFileSelected(file: UploadFile) {
  if (!file.raw) return
  uploadedFile.value = file.raw
  selectedSampleId.value = null
  selectedDatasetItem.value = null
  runEnhance(true)
}

function onGtSelected(file: UploadFile) {
  if (!file.raw) return
  gtFile.value = file.raw
  if (hasActiveSource()) {
    runEnhance(true)
  }
}

function scheduleLivePreview() {
  if (!livePreview.value || !hasActiveSource()) return
  if (debounceTimer) clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    runEnhance(false)
  }, 280)
}

async function runEnhance(saveHistory: boolean) {
  if (!hasActiveSource()) {
    ElMessage.warning('请先上传图片、选择样例或从快捷测试库选图')
    return
  }
  loading.value = true
  try {
    const res = await enhanceSingle({
      file: uploadedFile.value,
      gtFile: gtFile.value,
      sampleId: selectedSampleId.value,
      datasetId: selectedDatasetItem.value?.dataset_id ?? null,
      datasetFilename: selectedDatasetItem.value?.filename ?? null,
      useSampleGt: useSampleGt.value,
      algorithmCode: selectedAlgoCode.value,
      params: { ...paramValues },
      alpha: alpha.value,
      saveHistory,
    })
    result.value = res.item
    if (saveHistory) {
      ElMessage.success('增强完成，已归档至实验档案')
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '图像增强失败，请检查输入')
  } finally {
    loading.value = false
  }
}

function downloadEnhanced() {
  if (!result.value) return
  const link = document.createElement('a')
  link.href = result.value.output_url
  link.download = `enhanced_${result.value.algorithm_code}_${result.value.original_filename}`
  link.click()
}

function onKeyDown(e: KeyboardEvent) {
  const tag = (e.target as HTMLElement | null)?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA') return
  if (e.code === 'Space') {
    e.preventDefault()
    holdOriginal.value = true
  }
}

function onKeyUp(e: KeyboardEvent) {
  if (e.code === 'Space') {
    holdOriginal.value = false
  }
}

function onOpenDatasetEvent() {
  pickerOpen.value = true
}

onMounted(async () => {
  window.addEventListener('keydown', onKeyDown)
  window.addEventListener('keyup', onKeyUp)
  window.addEventListener('aqua:open-dataset', onOpenDatasetEvent)

  try {
    const [algos, sampleData, datasets] = await Promise.all([
      fetchAlgorithms(),
      fetchSamples(),
      fetchDatasets().catch(() => []),
    ])
    algorithms.value = algos
    samples.value = sampleData.images
    if (datasets.length > 0) {
      totalDatasetImages.value = datasets.reduce((sum, d) => sum + d.count, 0)
    }
    syncDefaultParams()
    if (samples.value.length > 0) {
      selectedSampleId.value = samples.value[0].id
      await runEnhance(false)
    }
  } catch {
    ElMessage.error('无法连接后端服务，请确认服务已启动')
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeyDown)
  window.removeEventListener('keyup', onKeyUp)
  window.removeEventListener('aqua:open-dataset', onOpenDatasetEvent)
})
</script>

<style scoped>
.studio-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 356px;
  gap: 12px;
  height: 100%;
  min-height: 0;
}

.canvas-column {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
  min-height: 0;
}

/* 顶部精简源条 */
.source-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  box-shadow: var(--panel-shadow);
  flex-wrap: wrap;
}

.source-left,
.source-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.source-btn {
  padding: 5px 11px;
  font-size: 12px;
}

.ds-btn {
  border-color: var(--accent-sonar);
  color: var(--accent-sonar-strong);
  background: var(--accent-sonar-dim);
}

.gt-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 700;
  color: var(--accent-gain);
  background: var(--accent-gain-bg);
  border: 1px solid color-mix(in srgb, var(--accent-gain) 40%, transparent);
  padding: 4px 8px;
  cursor: pointer;
}

.gt-toggle input {
  accent-color: var(--accent-gain);
  margin: 0;
}

.meta-readout {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  color: var(--text-secondary);
  padding: 4px 9px;
  background: var(--bg-sub);
  border: 1px solid var(--border-hairline);
}

.meta-name {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-main);
  font-weight: 600;
}

.meta-ms {
  color: var(--accent-sonar-strong);
  font-weight: 700;
}

/* 核心视口画布（默认随亮/暗主题自动切换，也可通过底部色块自由切换画布灰度） */
.optical-stage {
  position: relative;
  flex: 1;
  min-height: 0;
  background: var(--bg-sub);
  border: 1px solid var(--border-strong);
  box-shadow: var(--panel-shadow);
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.single-after-box {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.single-after-box img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

/* 底部悬浮毛玻璃控制 Dock（自适应亮/暗主题） */
.floating-dock {
  position: absolute;
  bottom: 12px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 12;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 10px;
  background: var(--bg-dock);
  backdrop-filter: blur(14px);
  border: 1px solid var(--border-strong);
  box-shadow: 0 8px 26px rgba(15, 23, 42, 0.18);
  clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 10px 100%, 0 calc(100% - 10px));
}

.dock-group {
  display: flex;
  align-items: center;
  gap: 3px;
}

.dock-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 600;
  padding: 4px 9px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.14s ease;
}

.dock-btn:hover {
  color: var(--text-main);
  background: var(--bg-hover);
}

.dock-btn.active {
  background: var(--accent-sonar-dim);
  border-color: var(--accent-sonar);
  color: var(--accent-sonar-strong);
  font-weight: 700;
}

.dock-dl {
  background: var(--accent-signal);
  border-color: var(--accent-signal-border);
  color: var(--accent-signal-ink);
  font-weight: 800;
}

.dock-dl:hover {
  background: var(--accent-signal-hover);
  color: var(--accent-signal-ink);
}

.dock-sep {
  width: 1px;
  height: 16px;
  background: var(--border-strong);
}

/* 底部 5 列整齐遥测条 */
.telemetry-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr)) 1.35fr;
  gap: 8px;
  flex-shrink: 0;
}

.kpi-tile {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  box-shadow: var(--panel-shadow);
  padding: 8px 11px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
}

.kpi-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 4px;
}

.kpi-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.kpi-delta {
  font-size: 10px;
  font-weight: 700;
  padding: 1px 5px;
  flex-shrink: 0;
}

.kpi-delta.pos {
  background: var(--accent-gain-bg);
  color: var(--accent-gain);
}

.kpi-delta.neg {
  background: var(--accent-warn-bg);
  color: var(--accent-warn);
}

.kpi-badge {
  font-size: 9px;
  font-weight: 700;
  color: var(--text-dim);
  background: var(--bg-sub);
  border: 1px solid var(--border-strong);
  padding: 0 4px;
}

.kpi-val {
  font-size: 19px;
  font-weight: 800;
  color: var(--text-main);
  margin: 3px 0 1px;
  line-height: 1.15;
}

.kpi-sub {
  font-size: 10px;
  color: var(--text-dim);
  white-space: nowrap;
}

/* 光谱通道恢复条 */
.spec-bars {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 5px;
}

.spec-row {
  display: grid;
  grid-template-columns: 14px minmax(0, 1fr) 26px;
  align-items: center;
  gap: 6px;
}

.sp-ch {
  font-size: 10px;
  font-weight: 800;
}
.sp-ch.r { color: #e11d48; }
.sp-ch.g { color: #059669; }
.sp-ch.b { color: #0284c7; }

.sp-track {
  position: relative;
  height: 7px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-hairline);
  overflow: hidden;
}

.sp-before {
  position: absolute;
  inset: 0 auto 0 0;
  background: var(--border-strong);
}

.sp-after {
  position: absolute;
  top: 1px;
  bottom: 1px;
  left: 0;
  transition: width 0.25s ease;
}
.sp-after.r { background: #f43f5e; }
.sp-after.g { background: #10b981; }
.sp-after.b { background: #0ea5e9; }

.sp-num {
  font-size: 10px;
  font-weight: 600;
  color: var(--text-secondary);
  text-align: right;
}

/* 右侧 Inspector 面板 */
.inspector-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

.insp-section {
  padding: 9px 14px;
  border-bottom: 1px solid var(--border-hairline);
}

.params-section {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  border-bottom: none;
}

.scope-placeholder {
  height: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--text-dim);
  background: var(--bg-sub);
  border: 1px dashed var(--border-strong);
  margin-top: 8px;
}

.info-chip {
  border: 1px solid var(--accent-sonar);
  background: var(--accent-sonar-dim);
  color: var(--accent-sonar-strong);
  font-size: 10px;
  font-weight: 700;
  padding: 1px 7px;
  cursor: pointer;
}

.algo-tip-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-main);
}

.algo-tip-sub {
  font-size: 11px;
  color: var(--accent-sonar-strong);
  margin: 2px 0 6px;
}

.algo-tip p {
  margin: 0;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.55;
}

.algo-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 7px;
  margin-top: 8px;
}

.algo-card-btn {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 7px 9px;
  background: var(--bg-sub);
  border: 1px solid var(--border-hairline);
  color: var(--text-main);
  cursor: pointer;
  text-align: left;
  clip-path: polygon(0 0, calc(100% - 7px) 0, 100% 7px, 100% 100%, 7px 100%, 0 calc(100% - 7px));
  transition: all 0.14s ease;
}

.algo-card-btn:hover {
  border-color: var(--accent-sonar);
  background: var(--accent-sonar-dim);
}

.algo-card-btn.active {
  background: var(--accent-signal);
  border-color: var(--accent-signal-border);
  color: var(--accent-signal-ink);
}

.algo-code {
  font-size: 9px;
  color: var(--text-dim);
  letter-spacing: 0.06em;
}

.algo-card-btn.active .algo-code {
  color: var(--accent-signal-ink);
  opacity: 0.72;
  font-weight: 800;
}

.algo-title {
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  width: 100%;
}

.dl-slot-strip {
  margin-top: 8px;
  padding: 5px 8px;
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 10px;
  color: var(--text-dim);
  background: var(--bg-sub);
  border: 1px dashed var(--border-strong);
}

.dl-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent-sonar);
}

.param-tools {
  display: flex;
  align-items: center;
  gap: 10px;
}

.live-check {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  font-weight: 600;
  color: var(--accent-sonar-strong);
  cursor: pointer;
}

.live-check input {
  accent-color: var(--accent-sonar);
  margin: 0;
}

.reset-link {
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  padding: 0;
}

.reset-link:hover {
  color: var(--accent-sonar-strong);
}

.param-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 6px;
}

.param-row {
  background: var(--bg-sub);
  border: 1px solid var(--border-hairline);
  padding: 5px 10px 0px;
}

.param-row :deep(.el-slider) {
  height: 24px;
}

.param-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-main);
}

.param-label-help {
  border-bottom: 1px dashed var(--border-strong);
  cursor: help;
}

.param-val {
  font-size: 12px;
  font-weight: 700;
  color: var(--accent-value-hl);
}

.insp-footer {
  padding: 10px 14px 12px;
  border-top: 1px solid var(--border-hairline);
  background: var(--bg-sub);
}

.exec-btn {
  width: 100%;
  padding: 10px 14px;
  font-size: 13px;
}

@media (max-width: 1120px) {
  .studio-layout {
    grid-template-columns: 1fr;
    height: auto;
  }
  .optical-stage {
    height: 440px;
  }
  .telemetry-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .spectrum-tile {
    grid-column: span 2;
  }
}
</style>
