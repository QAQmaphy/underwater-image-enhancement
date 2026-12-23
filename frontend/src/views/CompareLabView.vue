<template>
  <div class="compare-lab">
    <div class="page-header">
      <div>
        <h1 class="page-title">多算法横向对比实验室</h1>
        <p class="page-subtitle">
          同一张水下图像一键运行多种传统算法，直观对比视觉效果、UIQM / UCIQE / PSNR / SSIM 指标、推理耗时与 RGB 直方图
        </p>
      </div>
      <el-button type="primary" size="large" :loading="loading" @click="runCompare">
        开始多算法横向对比
      </el-button>
    </div>

    <div class="panel-card config-bar">
      <div class="config-block">
        <div class="block-title">输入图像（上传、快捷测试库或内置样例）</div>
        <div class="input-controls">
          <el-button type="primary" plain @click="pickerOpen = true">
            📚 从快捷测试库选图
          </el-button>
          <el-tag v-if="selectedDatasetItem" type="success" closable @close="selectedDatasetItem = null">
            {{ selectedDatasetItem.dataset_name }} / {{ selectedDatasetItem.filename }}
          </el-tag>
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onFileSelect"
          >
            <el-button plain>
              {{ uploadedFile ? `已选: ${uploadedFile.name}` : '上传自定义水下图片' }}
            </el-button>
          </el-upload>
          <el-select
            v-model="selectedSampleId"
            placeholder="或选内置精选样例"
            style="width: 220px"
            @change="onSampleSelect"
          >
            <el-option
              v-for="s in samples"
              :key="s.id"
              :label="`${s.scene_type} · ${s.name}`"
              :value="s.id"
            />
          </el-select>
          <el-checkbox v-if="!uploadedFile" v-model="useSampleGt">启用配套 GT 评测 PSNR/SSIM</el-checkbox>
        </div>
      </div>

      <div class="config-block">
        <div class="block-title">参与对比的算法（勾选 2~4 项）</div>
        <el-checkbox-group v-model="selectedAlgos">
          <el-checkbox
            v-for="algo in algorithms"
            :key="algo.code"
            :value="algo.code"
            :disabled="!algo.available"
          >
            {{ algo.name }}
            <el-tag v-if="!algo.available" size="small" type="warning" style="margin-left: 4px">
              预留 DL 接口
            </el-tag>
          </el-checkbox>
        </el-checkbox-group>
      </div>
    </div>

    <div v-loading="loading" element-loading-text="正在依次运行多算法并计算综合评估指标...">
      <template v-if="compareResult">
        <!-- 视觉效果对比矩阵 -->
        <div class="matrix-grid">
          <div class="panel-card img-card orig-card">
            <div class="img-card-head">
              <span class="card-title">原始输入图像</span>
              <el-tag size="small" type="info">基准原图</el-tag>
            </div>
            <img :src="compareResult.input_url" alt="Original" class="matrix-img" />
            <div class="img-card-foot mono-num">
              UIQM: {{ compareResult.items[0]?.metrics.uiqm_before.toFixed(3) }} · UCIQE:
              {{ compareResult.items[0]?.metrics.uciqe_before.toFixed(4) }}
            </div>
          </div>

          <div
            v-for="item in compareResult.items"
            :key="item.algorithm_code"
            class="panel-card img-card"
            @click="openInspectModal(item)"
          >
            <div class="img-card-head">
              <span class="card-title">{{ item.algorithm_name }}</span>
              <el-tag size="small" type="success">{{ item.infer_ms }} ms</el-tag>
            </div>
            <img :src="item.output_url" :alt="item.algorithm_name" class="matrix-img" />
            <div class="img-card-foot mono-num">
              <span>
                UIQM: <b>{{ item.metrics.uiqm_after.toFixed(3) }}</b>
              </span>
              <span>
                UCIQE: <b>{{ item.metrics.uciqe_after.toFixed(4) }}</b>
              </span>
              <span v-if="item.metrics.psnr !== null">
                PSNR: <b>{{ item.metrics.psnr.toFixed(2) }}</b>
              </span>
            </div>
          </div>
        </div>

        <!-- 客观指标详细对比表 -->
        <div class="panel-card table-card">
          <div class="section-head">
            <span>定量指标对比表（点击任意结果卡片可弹出交互分屏对比）</span>
            <span class="mono-num total-time">总耗时: {{ compareResult.elapsed_ms }} ms</span>
          </div>
          <el-table :data="compareResult.items" stripe border>
            <el-table-column prop="algorithm_name" label="算法名称" min-width="180" />
            <el-table-column label="UIQM (提升)" min-width="150">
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
            <el-table-column label="UCIQE (提升)" min-width="150">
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
            <el-table-column label="PSNR (dB)" min-width="110">
              <template #default="{ row }">
                <span class="mono-num" :class="{ 'best-val': row.metrics.psnr !== null && row.metrics.psnr === bestPsnr }">
                  {{ row.metrics.psnr !== null ? row.metrics.psnr.toFixed(2) : '-' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="SSIM" min-width="100">
              <template #default="{ row }">
                <span class="mono-num" :class="{ 'best-val': row.metrics.ssim !== null && row.metrics.ssim === bestSsim }">
                  {{ row.metrics.ssim !== null ? row.metrics.ssim.toFixed(4) : '-' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="R 通道均值恢复" min-width="140">
              <template #default="{ row }">
                <span class="mono-num">
                  {{ row.metrics.histogram_before.mean_r }} → <b>{{ row.metrics.histogram_after.mean_r }}</b>
                </span>
              </template>
            </el-table-column>
            <el-table-column label="单图耗时" min-width="100">
              <template #default="{ row }">
                <span class="mono-num" :class="{ 'best-val': row.infer_ms === bestMs }">
                  {{ row.infer_ms }} ms
                </span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- ECharts 指标图与直方图 -->
        <CompareMetricsChart :items="compareResult.items" />

        <div class="panel-card hist-switch-card">
          <div class="section-head">
            <span>RGB 三通道直方图对比</span>
            <el-radio-group v-model="selectedHistAlgo" size="small">
              <el-radio-button
                v-for="item in compareResult.items"
                :key="item.algorithm_code"
                :value="item.algorithm_code"
              >
                {{ item.algorithm_name }}
              </el-radio-button>
            </el-radio-group>
          </div>
          <RgbHistogramChart
            v-if="activeHistItem"
            :before="activeHistItem.metrics.histogram_before"
            :after="activeHistItem.metrics.histogram_after"
            :title="`${activeHistItem.algorithm_name} — 增强前后 RGB 直方图变化`"
          />
        </div>
      </template>

      <el-empty v-else description="点击右上角按钮开始多算法对比实验" />
    </div>

    <el-dialog v-model="inspectOpen" :title="inspectItem?.algorithm_name || '分屏精细对比'" width="780px">
      <ImageSplitSlider
        v-if="inspectItem"
        :before-url="inspectItem.input_url"
        :after-url="inspectItem.output_url"
        :after-label="inspectItem.algorithm_name"
      />
    </el-dialog>

    <DatasetPickerDialog v-model="pickerOpen" @select="onDatasetSelected" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, type UploadFile } from 'element-plus'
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

const activeHistItem = computed(() =>
  compareResult.value?.items.find((i) => i.algorithm_code === selectedHistAlgo.value) ||
  compareResult.value?.items[0] ||
  null
)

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
  padding: 16px 18px;
  margin-bottom: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.block-title {
  font-size: 13px;
  font-weight: 700;
  color: #334155;
  margin-bottom: 8px;
}

.input-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.matrix-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(235px, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}

.img-card {
  overflow: hidden;
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.16s ease;
}

.img-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 22px rgba(15, 23, 42, 0.1);
}

.orig-card {
  cursor: default;
  border-color: #94a3b8;
}

.img-card-head {
  padding: 10px 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 6px;
}

.card-title {
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}

.matrix-img {
  width: 100%;
  height: 175px;
  object-fit: cover;
  display: block;
  background: #071426;
}

.img-card-foot {
  padding: 8px 12px;
  font-size: 11px;
  color: #475569;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  background: #f8fafc;
}

.table-card,
.hist-switch-card {
  padding: 16px;
  margin-bottom: 18px;
}

.hist-switch-card {
  margin-top: 18px;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 14px;
  font-weight: 700;
  margin-bottom: 12px;
}

.total-time {
  font-size: 12px;
  color: #64748b;
}

.best-val {
  color: #0891b2;
  font-weight: 700;
}
</style>
