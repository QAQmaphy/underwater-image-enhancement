<template>
  <div class="compare-lab">
    <div class="page-header">
      <div>
        <div class="page-title-group">
          <h1 class="page-title">多算法对比实验室</h1>
          <span class="page-code">// 02 MULTI-ALGORITHM BENCHMARK</span>
        </div>
        <p class="page-subtitle">
          同一张水下图像一键运行多种传统算法，3×2 视觉矩阵（自动纳入 GT 真值参照）、冠军指标高亮与多维雷达图分析
        </p>
      </div>
      <button type="button" class="btn-signal" :disabled="loading" @click="runCompare">
        <el-icon><CaretRight /></el-icon>
        <span>{{ loading ? '正在并行评估...' : 'RUN BENCHMARK // 开始横向对比' }}</span>
      </button>
    </div>

    <!-- 紧凑战术控制栏 -->
    <div class="chamfer-panel config-bar">
      <div class="config-row">
        <div class="config-block">
          <div class="tac-heading" style="margin-bottom: 8px">
            <span><span class="code-prefix">// 01</span>TARGET_SOURCE 测试图像源</span>
          </div>
          <div class="input-controls">
            <button type="button" class="btn-ghost" @click="pickerOpen = true">
              <el-icon><Collection /></el-icon>
              <span>从快捷测试库选图</span>
            </button>
            <el-upload
              :auto-upload="false"
              :show-file-list="false"
              accept="image/*"
              :on-change="onFileSelect"
            >
              <button type="button" class="btn-ghost">
                <el-icon><Upload /></el-icon>
                <span>{{ uploadedFile ? uploadedFile.name : '上传本地图' }}</span>
              </button>
            </el-upload>
            <el-select
              v-model="selectedSampleId"
              placeholder="或选精选样例"
              style="width: 260px"
              @change="onSampleSelect"
            >
              <el-option
                v-for="s in samples"
                :key="s.id"
                :label="`${s.scene_type} · ${s.name}`"
                :value="s.id"
              />
            </el-select>
            <span v-if="selectedDatasetItem" class="ds-active-chip mono-num">
              {{ selectedDatasetItem.dataset_name }} / {{ selectedDatasetItem.filename }}
              <button type="button" class="chip-x" @click="selectedDatasetItem = null">×</button>
            </span>
            <label v-if="!uploadedFile" class="gt-check">
              <input v-model="useSampleGt" type="checkbox" />
              <span class="mono-num">启用配套 GT 真值</span>
            </label>
          </div>
        </div>

        <div class="config-block">
          <div class="tac-heading" style="margin-bottom: 8px">
            <span><span class="code-prefix">// 02</span>ACTIVE_ENGINES 参与对比算法</span>
          </div>
          <div class="algo-chip-group">
            <button
              v-for="algo in algorithms"
              :key="algo.code"
              type="button"
              class="algo-toggle"
              :class="{
                active: selectedAlgos.includes(algo.code),
                disabled: !algo.available,
              }"
              :disabled="!algo.available"
              @click="toggleAlgo(algo.code)"
            >
              <span class="toggle-led" />
              <span>{{ algo.name }}</span>
              <span v-if="!algo.available" class="mono-num dl-tag">DL 预留</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <div
      v-loading="loading"
      element-loading-text="BENCHMARKING // 正在依次执行多算法与质量指标计算..."
      class="result-region"
    >
      <template v-if="compareResult">
        <!-- 视觉效果对比矩阵（启用 GT 时自动凑满 3×2 完美六格！） -->
        <div class="matrix-grid">
          <div class="matrix-card ref-card">
            <div class="matrix-head">
              <span class="card-title">RAW // 原始输入</span>
              <span class="card-tag mono-num">INPUT</span>
            </div>
            <img :src="compareResult.input_url" alt="Original" class="matrix-img" />
            <div class="matrix-foot mono-num">
              <span>UIQM {{ compareResult.items[0]?.metrics.uiqm_before.toFixed(3) }}</span>
              <span>UCIQE {{ compareResult.items[0]?.metrics.uciqe_before.toFixed(4) }}</span>
            </div>
          </div>

          <div v-if="compareResult.gt_url" class="matrix-card gt-card">
            <div class="matrix-head">
              <span class="card-title">GT // 专家参考真值</span>
              <span class="card-tag gt-tag mono-num">REFERENCE</span>
            </div>
            <img :src="compareResult.gt_url" alt="Ground Truth" class="matrix-img" />
            <div class="matrix-foot mono-num">
              <span>PSNR / SSIM 基准对照</span>
            </div>
          </div>

          <div
            v-for="item in compareResult.items"
            :key="item.algorithm_code"
            class="matrix-card algo-result-card"
            @click="openInspectModal(item)"
          >
            <div class="matrix-head">
              <span class="card-title">{{ item.algorithm_name }}</span>
              <div class="head-badges">
                <span v-if="item.metrics.uiqm_after === bestUiqm" class="best-pill mono-num">BEST UIQM</span>
                <span class="card-tag ms-tag mono-num">{{ item.infer_ms }}ms</span>
              </div>
            </div>
            <div class="matrix-img-wrap">
              <img :src="item.output_url" :alt="item.algorithm_name" class="matrix-img" />
              <div class="hover-hint mono-num">点击精细分屏对比</div>
            </div>
            <div class="matrix-foot mono-num">
              <span>UIQM <b>{{ item.metrics.uiqm_after.toFixed(3) }}</b></span>
              <span>UCIQE <b>{{ item.metrics.uciqe_after.toFixed(4) }}</b></span>
              <span v-if="item.metrics.psnr !== null">PSNR <b>{{ item.metrics.psnr.toFixed(2) }}</b></span>
            </div>
          </div>
        </div>

        <!-- 定量指标对比表 -->
        <div class="chamfer-panel table-card">
          <div class="section-head">
            <div class="tac-heading">
              <span><span class="code-prefix">// 03</span>METRICS_TABLE 定量指标矩阵（最优项冰川蓝高亮）</span>
            </div>
            <span class="mono-num total-time">TOTAL {{ compareResult.elapsed_ms }} ms</span>
          </div>

          <el-table :data="compareResult.items" border size="small">
            <el-table-column prop="algorithm_name" label="算法名称" min-width="175" />
            <el-table-column label="UIQM (提升)" min-width="155">
              <template #default="{ row }">
                <span class="mono-num">
                  <b :class="{ 'best-val': row.metrics.uiqm_after === bestUiqm }">
                    {{ row.metrics.uiqm_after.toFixed(4) }}
                  </b>
                  <span :class="row.metrics.uiqm_delta >= 0 ? 'metric-positive' : 'metric-negative'">
                    ({{ row.metrics.uiqm_delta >= 0 ? '+' : '' }}{{ row.metrics.uiqm_delta.toFixed(3) }})
                  </span>
                </span>
              </template>
            </el-table-column>
            <el-table-column label="UCIQE (提升)" min-width="155">
              <template #default="{ row }">
                <span class="mono-num">
                  <b :class="{ 'best-val': row.metrics.uciqe_after === bestUciqe }">
                    {{ row.metrics.uciqe_after.toFixed(4) }}
                  </b>
                  <span :class="row.metrics.uciqe_delta >= 0 ? 'metric-positive' : 'metric-negative'">
                    ({{ row.metrics.uciqe_delta >= 0 ? '+' : '' }}{{ row.metrics.uciqe_delta.toFixed(3) }})
                  </span>
                </span>
              </template>
            </el-table-column>
            <el-table-column label="PSNR (dB)" min-width="105">
              <template #default="{ row }">
                <span
                  class="mono-num"
                  :class="{ 'best-val': row.metrics.psnr !== null && row.metrics.psnr === bestPsnr }"
                >
                  {{ row.metrics.psnr !== null ? row.metrics.psnr.toFixed(2) : '--' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="SSIM" min-width="95">
              <template #default="{ row }">
                <span
                  class="mono-num"
                  :class="{ 'best-val': row.metrics.ssim !== null && row.metrics.ssim === bestSsim }"
                >
                  {{ row.metrics.ssim !== null ? row.metrics.ssim.toFixed(4) : '--' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="红通道均值恢复" min-width="135">
              <template #default="{ row }">
                <span class="mono-num">
                  {{ row.metrics.histogram_before.mean_r }} → <b>{{ row.metrics.histogram_after.mean_r }}</b>
                </span>
              </template>
            </el-table-column>
            <el-table-column label="单图耗时" min-width="95">
              <template #default="{ row }">
                <span class="mono-num" :class="{ 'best-val': row.infer_ms === bestMs }">
                  {{ row.infer_ms }} ms
                </span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 柱折图 + 雷达图 -->
        <CompareMetricsChart :items="compareResult.items" />

        <!-- RGB 直方图对比切换 -->
        <div class="chamfer-panel hist-switch-card">
          <div class="section-head">
            <div class="tac-heading">
              <span><span class="code-prefix">// 04</span>RGB_HISTOGRAM 通道分布对比</span>
            </div>
            <div class="hist-tabs">
              <button
                v-for="item in compareResult.items"
                :key="item.algorithm_code"
                type="button"
                class="hist-tab-btn"
                :class="{ active: selectedHistAlgo === item.algorithm_code }"
                @click="selectedHistAlgo = item.algorithm_code"
              >
                {{ item.algorithm_name }}
              </button>
            </div>
          </div>
          <RgbHistogramChart
            v-if="activeHistItem"
            :before="activeHistItem.metrics.histogram_before"
            :after="activeHistItem.metrics.histogram_after"
            :title="`${activeHistItem.algorithm_name} — 增强前后 RGB 像素分布`"
          />
        </div>
      </template>

      <el-empty v-else-if="!loading" description="点击右上角按钮开始多算法对比实验" />
    </div>

    <!-- 精细分屏弹窗（支持与原图或 GT 任意切换对比） -->
    <el-dialog
      v-model="inspectOpen"
      :title="inspectItem ? `SPLIT INSPECTOR // ${inspectItem.algorithm_name}` : '分屏精细对比'"
      width="min(860px, 94vw)"
    >
      <div v-if="inspectItem" class="modal-inspect">
        <div v-if="compareResult?.gt_url" class="modal-ref-bar">
          <span class="mono-num" style="font-size: 11px; color: var(--text-secondary)">左侧对照基准：</span>
          <button
            type="button"
            class="hist-tab-btn"
            :class="{ active: inspectLeftMode === 'raw' }"
            @click="inspectLeftMode = 'raw'"
          >
            原始输入 RAW
          </button>
          <button
            type="button"
            class="hist-tab-btn"
            :class="{ active: inspectLeftMode === 'gt' }"
            @click="inspectLeftMode = 'gt'"
          >
            专家参考真值 GT
          </button>
        </div>
        <div style="height: 460px">
          <ImageSplitSlider
            :before-url="inspectLeftMode === 'gt' && compareResult?.gt_url ? compareResult.gt_url : inspectItem.input_url"
            :before-label="inspectLeftMode === 'gt' ? 'GT // 专家真值' : 'RAW // 原始输入'"
            :after-url="inspectItem.output_url"
            :after-label="inspectItem.algorithm_name"
          />
        </div>
      </div>
    </el-dialog>

    <DatasetPickerDialog v-model="pickerOpen" @select="onDatasetSelected" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, type UploadFile } from 'element-plus'
import { CaretRight, Collection, Upload } from '@element-plus/icons-vue'
import { enhanceCompare, fetchAlgorithms, fetchSamples } from '@/api/client'
import CompareMetricsChart from '@/components/CompareMetricsChart.vue'
import DatasetPickerDialog from '@/components/DatasetPickerDialog.vue'
import ImageSplitSlider from '@/components/ImageSplitSlider.vue'
import RgbHistogramChart from '@/components/RgbHistogramChart.vue'
import type {
  AlgorithmInfo,
  CompareEnhanceResponse,
  DatasetImageItem,
  EnhanceItem,
  SampleImageInfo,
} from '@/types/api'

const algorithms = ref<AlgorithmInfo[]>([])
const samples = ref<SampleImageInfo[]>([])
const selectedAlgos = ref<string[]>(['ancuti_fusion', 'clahe_wb', 'msrcr', 'udcp'])
const selectedSampleId = ref<string | null>(null)
const selectedDatasetItem = ref<DatasetImageItem | null>(null)
const pickerOpen = ref(false)
const uploadedFile = ref<File | null>(null)
const useSampleGt = ref(true)
const loading = ref(false)
const compareResult = ref<CompareEnhanceResponse | null>(null)
const selectedHistAlgo = ref<string>('')
const inspectOpen = ref(false)
const inspectItem = ref<EnhanceItem | null>(null)
const inspectLeftMode = ref<'raw' | 'gt'>('raw')

const bestUiqm = computed(() =>
  Math.max(...(compareResult.value?.items.map((i) => i.metrics.uiqm_after) || [-999]))
)
const bestUciqe = computed(() =>
  Math.max(...(compareResult.value?.items.map((i) => i.metrics.uciqe_after) || [-999]))
)
const bestPsnr = computed(() =>
  Math.max(...(compareResult.value?.items.map((i) => i.metrics.psnr ?? -999) || [-999]))
)
const bestSsim = computed(() =>
  Math.max(...(compareResult.value?.items.map((i) => i.metrics.ssim ?? -999) || [-999]))
)
const bestMs = computed(() =>
  Math.min(...(compareResult.value?.items.map((i) => i.infer_ms) || [999999]))
)

const activeHistItem = computed(
  () =>
    compareResult.value?.items.find((i) => i.algorithm_code === selectedHistAlgo.value) ||
    compareResult.value?.items[0] ||
    null
)

function toggleAlgo(code: string) {
  if (selectedAlgos.value.includes(code)) {
    selectedAlgos.value = selectedAlgos.value.filter((c) => c !== code)
  } else {
    selectedAlgos.value = [...selectedAlgos.value, code]
  }
}

function onFileSelect(file: UploadFile) {
  if (file.raw) {
    uploadedFile.value = file.raw
    selectedSampleId.value = null
    selectedDatasetItem.value = null
  }
}

function onSampleSelect() {
  uploadedFile.value = null
  selectedDatasetItem.value = null
}

function onDatasetSelected(item: DatasetImageItem) {
  uploadedFile.value = null
  selectedSampleId.value = null
  selectedDatasetItem.value = item
  runCompare()
}

function openInspectModal(item: EnhanceItem) {
  inspectItem.value = item
  inspectLeftMode.value = 'raw'
  inspectOpen.value = true
}

async function runCompare() {
  if (!uploadedFile.value && !selectedDatasetItem.value && !selectedSampleId.value) {
    ElMessage.warning('请选择图片、快捷测试库或内置样例')
    return
  }
  if (selectedAlgos.value.length === 0) {
    ElMessage.warning('请至少勾选一种算法')
    return
  }
  loading.value = true
  try {
    const res = await enhanceCompare({
      file: uploadedFile.value,
      sampleId: selectedSampleId.value,
      datasetId: selectedDatasetItem.value?.dataset_id ?? null,
      datasetFilename: selectedDatasetItem.value?.filename ?? null,
      useSampleGt: useSampleGt.value,
      algorithms: selectedAlgos.value,
      alpha: 1.0,
    })
    compareResult.value = res
    selectedHistAlgo.value = res.items[0]?.algorithm_code || ''
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '多算法对比失败')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    const [algos, sampleData] = await Promise.all([fetchAlgorithms(), fetchSamples()])
    algorithms.value = algos
    samples.value = sampleData.images
    if (samples.value.length > 0) {
      selectedSampleId.value = samples.value[0].id
      await runCompare()
    }
  } catch {
    ElMessage.error('初始化对比实验室失败')
  }
})
</script>

<style scoped>
.config-bar {
  padding: 14px 16px;
  margin-bottom: 16px;
}

.config-row {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.input-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.ds-active-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  font-weight: 600;
  color: var(--accent-sonar-strong);
  background: var(--accent-sonar-dim);
  border: 1px solid var(--accent-sonar);
  padding: 4px 8px;
}

.chip-x {
  border: none;
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 13px;
  padding: 0;
}

.gt-check {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 700;
  color: var(--accent-gain);
  cursor: pointer;
}

.gt-check input {
  accent-color: var(--accent-gain);
}

.algo-chip-group {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.algo-toggle {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 12px;
  background: var(--bg-sub);
  border: 1px solid var(--border-strong);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  clip-path: polygon(0 0, calc(100% - 7px) 0, 100% 7px, 100% 100%, 7px 100%, 0 calc(100% - 7px));
  transition: all 0.15s ease;
}

.algo-toggle.active {
  background: var(--accent-sonar-dim);
  border-color: var(--accent-sonar);
  color: var(--text-main);
}

.algo-toggle.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.toggle-led {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-dim);
}

.algo-toggle.active .toggle-led {
  background: var(--accent-sonar);
  box-shadow: 0 0 6px var(--accent-sonar);
}

.dl-tag {
  font-size: 10px;
  color: var(--text-dim);
  border: 1px solid var(--border-strong);
  padding: 0 5px;
}

.result-region {
  min-height: 240px;
}

.matrix-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.matrix-card {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  box-shadow: var(--panel-shadow);
  overflow: hidden;
  transition: border-color 0.15s ease, transform 0.15s ease;
}

.algo-result-card {
  cursor: pointer;
}

.algo-result-card:hover {
  border-color: var(--accent-sonar);
  transform: translateY(-2px);
}

.gt-card {
  border-color: color-mix(in srgb, var(--accent-gain) 55%, transparent);
}

.matrix-head {
  padding: 8px 11px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
  border-bottom: 1px solid var(--border-hairline);
  background: var(--bg-panel);
}

.card-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-main);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.head-badges {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}

.card-tag {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  color: var(--text-secondary);
  background: var(--bg-elevated);
}

.gt-tag {
  color: var(--accent-gain);
  background: var(--accent-gain-bg);
}

.ms-tag {
  color: var(--accent-sonar-strong);
  background: var(--accent-sonar-dim);
}

.best-pill {
  font-size: 9px;
  font-weight: 800;
  padding: 1px 5px;
  background: var(--accent-signal);
  color: var(--accent-signal-ink);
}

.matrix-img-wrap {
  position: relative;
}

.matrix-img {
  width: 100%;
  height: 195px;
  object-fit: cover;
  display: block;
  background: var(--bg-sub);
}

.hover-hint {
  position: absolute;
  inset: auto 0 0 0;
  padding: 5px;
  text-align: center;
  font-size: 11px;
  font-weight: 700;
  color: #ffffff;
  background: rgba(15, 23, 42, 0.84);
  opacity: 0;
  transition: opacity 0.15s ease;
}

.algo-result-card:hover .hover-hint {
  opacity: 1;
}

.matrix-foot {
  padding: 7px 11px;
  font-size: 11px;
  color: var(--text-secondary);
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  background: var(--bg-sub);
  border-top: 1px solid var(--border-hairline);
}

.matrix-foot b {
  color: var(--text-main);
}

.table-card,
.hist-switch-card {
  padding: 14px 16px;
  margin-bottom: 16px;
}

.hist-switch-card {
  margin-top: 16px;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}

.total-time {
  font-size: 11px;
  font-weight: 700;
  color: var(--accent-sonar-strong);
}

.best-val {
  display: inline-block;
  padding: 0 5px;
  background: var(--accent-signal);
  color: var(--accent-signal-ink);
  font-weight: 800;
}

.hist-tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.hist-tab-btn {
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 600;
  background: var(--bg-sub);
  border: 1px solid var(--border-strong);
  color: var(--text-secondary);
  cursor: pointer;
}

.hist-tab-btn.active {
  background: var(--accent-sonar-dim);
  border-color: var(--accent-sonar);
  color: var(--accent-sonar-strong);
}

.modal-ref-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

@media (max-width: 980px) {
  .matrix-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .matrix-grid {
    grid-template-columns: 1fr;
  }
}
</style>
