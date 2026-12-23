<template>
  <div class="workbench">
    <div class="page-header">
      <div>
        <h1 class="page-title">单图增强工作台</h1>
        <p class="page-subtitle">
          上传任意水下图像或一键载入内置退化样例，支持 4 种传统算法实时调参、分屏滑块对比、同步局部放大镜与质量评估
        </p>
      </div>
      <div class="header-actions">
        <el-button v-if="result" type="primary" plain @click="downloadEnhanced">
          下载增强图
        </el-button>
        <el-button type="primary" :loading="loading" @click="runEnhance(true)">
          立即执行增强并保存记录
        </el-button>
      </div>
    </div>

    <div class="workspace-grid">
      <!-- 左侧控制栏 -->
      <div class="panel-card control-panel">
        <div class="section-label">1. 选择输入图像</div>

        <el-upload
          class="upload-drop"
          drag
          :auto-upload="false"
          :show-file-list="false"
          accept="image/*"
          :on-change="onFileSelected"
        >
          <div class="upload-inner">
            <div class="upload-icon">📷</div>
            <div class="upload-text">
              {{ uploadedFile ? uploadedFile.name : '拖拽水下图片到此，或点击选择' }}
            </div>
            <div class="upload-hint">支持 PNG / JPG / BMP / WEBP</div>
          </div>
        </el-upload>

        <el-button
          type="primary"
          plain
          class="dataset-trigger-btn"
          @click="pickerOpen = true"
        >
          📚 从快捷测试库选图（UIEB / U45 共 {{ totalDatasetImages }} 张）
        </el-button>

        <div v-if="selectedDatasetItem" class="selected-dataset-pill">
          <img :src="selectedDatasetItem.thumb_url" :alt="selectedDatasetItem.filename" />
          <div class="pill-info">
            <div class="pill-ds">{{ selectedDatasetItem.dataset_name }}</div>
            <div class="pill-fn">{{ selectedDatasetItem.filename }}</div>
          </div>
          <el-tag v-if="selectedDatasetItem.has_gt" size="small" type="success">含 GT</el-tag>
        </div>

        <div class="sample-strip-label">快捷精选样例（含参考真值 GT）：</div>
        <div class="sample-grid">
          <div
            v-for="s in samples"
            :key="s.id"
            class="sample-chip"
            :class="{ active: !uploadedFile && !selectedDatasetItem && selectedSampleId === s.id }"
            @click="selectSample(s)"
          >
            <img :src="s.image_url" :alt="s.name" />
            <div class="sample-meta">
              <div class="sample-tag">{{ s.scene_type }}</div>
              <div class="sample-name">{{ s.name }}</div>
            </div>
          </div>
        </div>

        <div class="gt-row">
          <el-checkbox
            v-if="!uploadedFile && (selectedSampleId || selectedDatasetItem?.has_gt)"
            v-model="useSampleGt"
          >
            使用配套真值 GT（同步计算 PSNR / SSIM）
          </el-checkbox>
          <div v-else class="gt-upload-box">
            <el-upload
              :auto-upload="false"
              :show-file-list="false"
              accept="image/*"
              :on-change="onGtSelected"
            >
              <el-button size="small" plain>
                {{ gtFile ? `已选 GT: ${gtFile.name}` : '+ 可选上传参考真值图 (GT)' }}
              </el-button>
            </el-upload>
            <el-button v-if="gtFile" size="small" link type="danger" @click="gtFile = null">
              清除
            </el-button>
          </div>
        </div>

        <el-divider />

        <div class="section-label">2. 选择增强算法</div>
        <el-select v-model="selectedAlgoCode" style="width: 100%" @change="onAlgoChange">
          <el-option
            v-for="algo in algorithms"
            :key="algo.code"
            :label="algo.available ? algo.name : `${algo.name}（待接入）`"
            :value="algo.code"
            :disabled="!algo.available"
          >
            <div class="algo-option">
              <span>{{ algo.name }}</span>
              <el-tag size="small" :type="algo.category === 'traditional' ? 'primary' : 'warning'">
                {{ algo.category === 'traditional' ? '传统算法' : 'DL 预留' }}
              </el-tag>
            </div>
          </el-option>
        </el-select>

        <div v-if="currentAlgo" class="algo-desc-box">
          <div class="algo-sub">{{ currentAlgo.subcategory }}</div>
          <p>{{ currentAlgo.description }}</p>
        </div>

        <div class="section-label" style="margin-top: 14px">
          <span>3. 实时算法参数调节</span>
          <el-switch v-model="livePreview" size="small" active-text="拖动实时预览" />
        </div>

        <div class="param-list">
          <div class="param-item">
            <div class="param-head">
              <span>增强融合强度 α</span>
              <span class="mono-num">{{ alpha.toFixed(2) }}</span>
            </div>
            <el-slider
              v-model="alpha"
              :min="0"
              :max="1"
              :step="0.05"
              @input="scheduleLivePreview"
            />
          </div>

          <div v-for="spec in currentAlgo?.params || []" :key="spec.name" class="param-item">
            <div class="param-head">
              <el-tooltip :content="spec.description" placement="top">
                <span class="param-name">{{ spec.label }}</span>
              </el-tooltip>
              <span class="mono-num">{{ paramValues[spec.name] }}</span>
            </div>
            <el-slider
              v-model="paramValues[spec.name]"
              :min="spec.min"
              :max="spec.max"
              :step="spec.step"
              @input="scheduleLivePreview"
            />
          </div>

          <el-button size="small" plain style="width: 100%" @click="resetParams">
            恢复算法默认参数
          </el-button>
        </div>
      </div>

      <!-- 右侧展示与定量分析区 -->
      <div class="viewer-column">
        <div class="panel-card stage-card">
          <div class="stage-toolbar">
            <el-radio-group v-model="viewMode" size="small">
              <el-radio-button value="split">左右分屏对比</el-radio-button>
              <el-radio-button value="pair">并排 + 局部放大镜</el-radio-button>
              <el-radio-button value="after">仅看增强结果</el-radio-button>
            </el-radio-group>
            <div v-if="result" class="meta-pills">
              <el-tag type="info" size="small">{{ result.width }} × {{ result.height }}</el-tag>
              <el-tag type="success" size="small">耗时 {{ result.infer_ms }} ms</el-tag>
            </div>
          </div>

          <div v-loading="loading" element-loading-text="正在执行水下增强与质量分析..." class="stage-body">
            <template v-if="result">
              <ImageSplitSlider
                v-if="viewMode === 'split'"
                :before-url="result.input_url"
                :after-url="result.output_url"
                :after-label="result.algorithm_name"
              />
              <ImageMagnifierPair
                v-else-if="viewMode === 'pair'"
                :before-url="result.input_url"
                :after-url="result.output_url"
                :after-label="result.algorithm_name"
              />
              <div v-else class="single-after-box">
                <img :src="result.output_url" :alt="result.algorithm_name" />
              </div>
            </template>
            <el-empty v-else description="请选择水下图片或点击内置样例开始增强" />
          </div>
        </div>

        <!-- 客观质量指标卡片 -->
        <div v-if="result" class="metrics-grid">
          <div class="panel-card metric-tile">
            <div class="tile-label">UIQM 水下综合质量（越高越好）</div>
            <div class="tile-main mono-num">
              {{ result.metrics.uiqm_after.toFixed(3) }}
              <span :class="result.metrics.uiqm_delta >= 0 ? 'metric-positive' : 'metric-negative'">
                ({{ result.metrics.uiqm_delta >= 0 ? '+' : '' }}{{ result.metrics.uiqm_delta.toFixed(3) }})
              </span>
            </div>
            <div class="tile-sub">
              原图: {{ result.metrics.uiqm_before.toFixed(3) }} · 色彩 UICM
              {{ result.metrics.uiqm_detail_after?.uicm ?? '-' }}
            </div>
          </div>

          <div class="panel-card metric-tile">
            <div class="tile-label">UCIQE 水下彩色质量（越高越好）</div>
            <div class="tile-main mono-num">
              {{ result.metrics.uciqe_after.toFixed(4) }}
              <span :class="result.metrics.uciqe_delta >= 0 ? 'metric-positive' : 'metric-negative'">
                ({{ result.metrics.uciqe_delta >= 0 ? '+' : '' }}{{ result.metrics.uciqe_delta.toFixed(4) }})
              </span>
            </div>
            <div class="tile-sub">原图: {{ result.metrics.uciqe_before.toFixed(4) }}</div>
          </div>

          <div class="panel-card metric-tile">
            <div class="tile-label">PSNR 峰值信噪比（有参考 GT）</div>
            <div class="tile-main mono-num">
              {{ result.metrics.psnr !== null ? `${result.metrics.psnr.toFixed(2)} dB` : '未提供 GT' }}
            </div>
            <div class="tile-sub">上传或启用样例 GT 时自动计算</div>
          </div>

          <div class="panel-card metric-tile">
            <div class="tile-label">SSIM 结构相似性（有参考 GT）</div>
            <div class="tile-main mono-num">
              {{ result.metrics.ssim !== null ? result.metrics.ssim.toFixed(4) : '未提供 GT' }}
            </div>
            <div class="tile-sub">越接近 1.0000 说明结构保真度越高</div>
          </div>
        </div>

        <!-- RGB 直方图可视化 -->
        <div v-if="result" class="panel-card hist-card">
          <RgbHistogramChart
            :before="result.metrics.histogram_before"
            :after="result.metrics.histogram_after"
          />
        </div>
      </div>
    </div>

    <DatasetPickerDialog v-model="pickerOpen" @select="onDatasetSelected" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, type UploadFile } from 'element-plus'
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
const paramValues = reactive<Record<string, number>>({})
const loading = ref(false)
const result = ref<EnhanceItem | null>(null)

let debounceTimer: ReturnType<typeof setTimeout> | null = null

const currentAlgo = computed(() =>
  algorithms.value.find((a) => a.code === selectedAlgoCode.value)
)

function syncDefaultParams() {
  Object.keys(paramValues).forEach((k) => delete paramValues[k])
  currentAlgo.value?.params.forEach((p) => {
    paramValues[p.name] = p.default
  })
}

function hasActiveSource(): boolean {
  return Boolean(uploadedFile.value || selectedDatasetItem.value || selectedSampleId.value)
}

function onAlgoChange() {
  syncDefaultParams()
  if (hasActiveSource()) {
    runEnhance(true)
  }
}

function resetParams() {
  alpha.value = 1.0
  syncDefaultParams()
  if (hasActiveSource()) {
    runEnhance(false)
  }
}

function selectSample(sample: SampleImageInfo) {
  uploadedFile.value = null
  gtFile.value = null
  selectedDatasetItem.value = null
  selectedSampleId.value = sample.id
  runEnhance(true)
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
  if (!livePreview.value) return
  if (!hasActiveSource()) return
  if (debounceTimer) clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    runEnhance(false)
  }, 320)
}

async function runEnhance(saveHistory: boolean) {
  if (!hasActiveSource()) {
    ElMessage.warning('请先上传图片、选择内置样例或从快捷测试库选图')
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

onMounted(async () => {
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
    ElMessage.error('无法连接后端服务，请确认 FastAPI 服务已启动')
  }
})
</script>

<style scoped>
.header-actions {
  display: flex;
  gap: 10px;
}

.workspace-grid {
  display: grid;
  grid-template-columns: 350px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}

.control-panel {
  padding: 18px;
}

.section-label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
  margin-bottom: 10px;
}

.upload-drop :deep(.el-upload-dragger) {
  padding: 16px 12px;
  border-radius: 10px;
  border-color: #cbd5e1;
  background: #f8fafc;
}

.upload-icon {
  font-size: 26px;
}

.upload-text {
  font-size: 13px;
  font-weight: 600;
  color: #1e293b;
  margin-top: 4px;
  word-break: break-all;
}

.upload-hint {
  font-size: 11px;
  color: #64748b;
  margin-top: 2px;
}

.dataset-trigger-btn {
  width: 100%;
  margin-top: 10px;
  font-weight: 600;
}

.selected-dataset-pill {
  margin-top: 10px;
  padding: 7px 10px;
  border-radius: 9px;
  background: #ecfeff;
  border: 1.5px solid #0891b2;
  display: flex;
  align-items: center;
  gap: 10px;
}

.selected-dataset-pill img {
  width: 48px;
  height: 36px;
  object-fit: cover;
  border-radius: 5px;
}

.pill-info {
  flex: 1;
  min-width: 0;
}

.pill-ds {
  font-size: 11px;
  font-weight: 700;
  color: #0369a1;
}

.pill-fn {
  font-size: 12px;
  color: #0f172a;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sample-strip-label {
  margin: 12px 0 8px;
  font-size: 12px;
  color: #475569;
  font-weight: 500;
}

.sample-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.sample-chip {
  border: 1.5px solid #e2e8f0;
  border-radius: 9px;
  overflow: hidden;
  cursor: pointer;
  background: #fff;
  transition: all 0.16s ease;
}

.sample-chip:hover {
  border-color: #38bdf8;
}

.sample-chip.active {
  border-color: #0891b2;
  box-shadow: 0 0 0 2px rgba(8, 145, 178, 0.2);
}

.sample-chip img {
  width: 100%;
  height: 58px;
  object-fit: cover;
  display: block;
}

.sample-meta {
  padding: 5px 7px;
}

.sample-tag {
  font-size: 10px;
  color: #0891b2;
  font-weight: 700;
}

.sample-name {
  font-size: 11px;
  color: #334155;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.gt-row {
  margin-top: 10px;
}

.gt-upload-box {
  display: flex;
  align-items: center;
  gap: 8px;
}

.algo-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  gap: 8px;
}

.algo-desc-box {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 9px;
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  font-size: 12px;
  color: #334155;
  line-height: 1.55;
}

.algo-sub {
  font-weight: 700;
  color: #0369a1;
  margin-bottom: 4px;
}

.algo-desc-box p {
  margin: 0;
}

.param-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.param-item {
  background: #f8fafc;
  padding: 8px 12px 2px;
  border-radius: 8px;
  border: 1px solid #eef2f6;
}

.param-head {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #334155;
  font-weight: 600;
}

.param-name {
  border-bottom: 1px dashed #94a3b8;
  cursor: help;
}

.viewer-column {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.stage-card {
  padding: 16px;
}

.stage-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}

.meta-pills {
  display: flex;
  gap: 8px;
}

.stage-body {
  min-height: 330px;
}

.single-after-box {
  background: #071426;
  border-radius: 12px;
  overflow: hidden;
  display: flex;
  justify-content: center;
}

.single-after-box img {
  max-width: 100%;
  max-height: 520px;
  object-fit: contain;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.metric-tile {
  padding: 14px 16px;
}

.tile-label {
  font-size: 12px;
  color: #64748b;
}

.tile-main {
  font-size: 20px;
  font-weight: 700;
  color: #0f172a;
  margin: 6px 0 4px;
}

.tile-main span {
  font-size: 12px;
}

.tile-sub {
  font-size: 11px;
  color: #94a3b8;
}

.hist-card {
  padding: 16px;
}

@media (max-width: 1180px) {
  .workspace-grid {
    grid-template-columns: 1fr;
  }
  .metrics-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
