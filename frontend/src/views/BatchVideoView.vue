<template>
  <div class="batch-video">
    <div class="page-header">
      <div>
        <h1 class="page-title">批量图像处理与水下视频增强</h1>
        <p class="page-subtitle">
          支持多图异步批量增强并打包导出（含指标 CSV），以及水下视频逐帧增强与左右分屏对比输出（FFmpeg H.264 浏览器直播）
        </p>
      </div>
    </div>

    <el-tabs v-model="activeTab" type="border-card" class="mode-tabs">
      <!-- Tab 1: 批量图像处理 -->
      <el-tab-pane label="批量图像增强（ZIP + CSV 打包）" name="batch">
        <div class="two-col">
          <div class="config-col">
            <div class="sub-title">1. 选择待处理水下图片（快捷库多选或本地上传）</div>
            <el-button
              type="primary"
              plain
              style="width: 100%; margin-bottom: 10px; font-weight: 600"
              @click="batchPickerOpen = true"
            >
              📚 从快捷测试库批量选图（已选 {{ batchDatasetItems.length }} 张）
            </el-button>

            <div v-if="batchDatasetItems.length" class="picked-batch-box">
              <div class="picked-batch-head">
                <span>测试库已选 {{ batchDatasetItems.length }} 张：</span>
                <el-button size="small" type="danger" link @click="batchDatasetItems = []">清空</el-button>
              </div>
              <div class="picked-thumbs">
                <img
                  v-for="item in batchDatasetItems.slice(0, 8)"
                  :key="`${item.dataset_id}:${item.filename}`"
                  :src="item.thumb_url"
                  :title="item.filename"
                  alt="thumb"
                />
                <span v-if="batchDatasetItems.length > 8" class="more-badge">
                  +{{ batchDatasetItems.length - 8 }}
                </span>
              </div>
            </div>

            <el-upload
              drag
              multiple
              :auto-upload="false"
              accept="image/*"
              :file-list="batchFileList"
              :on-change="onBatchFilesChange"
              :on-remove="onBatchFilesChange"
            >
              <div style="padding: 8px 0">
                <div style="font-size: 24px">🗂️</div>
                <div style="font-size: 13px; font-weight: 600; margin-top: 4px">
                  或拖拽本地图片到此（已上传 {{ batchFiles.length }} 张）
                </div>
              </div>
            </el-upload>

            <div class="sub-title" style="margin-top: 14px">2. 选择批处理算法与融合强度</div>
            <el-select v-model="batchAlgo" style="width: 100%; margin-bottom: 12px">
              <el-option
                v-for="a in availableAlgos"
                :key="a.code"
                :label="a.name"
                :value="a.code"
              />
            </el-select>

            <div class="slider-row">
              <span>增强强度 α：{{ batchAlpha.toFixed(2) }}</span>
              <el-slider v-model="batchAlpha" :min="0" :max="1" :step="0.05" />
            </div>

            <div class="btn-row">
              <el-button
                type="primary"
                :loading="batchSubmitting"
                :disabled="batchFiles.length + batchDatasetItems.length === 0"
                @click="startBatch"
              >
                开始批量增强（共 {{ batchFiles.length + batchDatasetItems.length }} 张）
              </el-button>
              <el-button
                v-if="batchTask && (batchTask.status === 'running' || batchTask.status === 'pending')"
                type="danger"
                plain
                @click="onCancelTask(batchTask.task_id)"
              >
                取消任务
              </el-button>
            </div>
          </div>

          <div class="result-col">
            <div class="sub-title">批处理进度与结果</div>
            <template v-if="batchTask">
              <div class="progress-box">
                <div class="progress-head">
                  <span>
                    状态：<el-tag :type="statusTagType(batchTask.status)">{{ statusLabel(batchTask.status) }}</el-tag>
                  </span>
                  <span class="mono-num">
                    {{ batchTask.completed_count }} / {{ batchTask.total_count }} 张 ·
                    {{ (batchTask.elapsed_ms / 1000).toFixed(2) }} s
                  </span>
                </div>
                <el-progress
                  :percentage="Math.round(batchTask.progress)"
                  :status="batchTask.status === 'completed' ? 'success' : batchTask.status === 'failed' ? 'exception' : undefined"
                  :stroke-width="12"
                />
                <div v-if="batchTask.download_url" style="margin-top: 12px">
                  <el-button type="success" @click="triggerDownload(batchTask.download_url!)">
                    下载结果压缩包 ZIP（含全部增强图 + metrics_report.csv）
                  </el-button>
                </div>
              </div>

              <el-table v-if="batchTask.items.length" :data="batchTask.items" size="small" border style="margin-top: 14px">
                <el-table-column label="增强前后" width="136">
                  <template #default="{ row }">
                    <div class="thumb-pair">
                      <img :src="row.input_url" alt="in" />
                      <span>→</span>
                      <img :src="row.output_url" alt="out" />
                    </div>
                  </template>
                </el-table-column>
                <el-table-column prop="original_filename" label="文件名" min-width="100" show-overflow-tooltip />
                <el-table-column label="UIQM" width="112">
                  <template #default="{ row }">
                    <span class="mono-num">
                      {{ row.metrics.uiqm_before.toFixed(2) }}→<b>{{ row.metrics.uiqm_after.toFixed(2) }}</b>
                    </span>
                  </template>
                </el-table-column>
                <el-table-column label="UCIQE" width="118">
                  <template #default="{ row }">
                    <span class="mono-num">
                      {{ row.metrics.uciqe_before.toFixed(3) }}→<b>{{ row.metrics.uciqe_after.toFixed(3) }}</b>
                    </span>
                  </template>
                </el-table-column>
                <el-table-column label="耗时" width="76">
                  <template #default="{ row }">{{ row.infer_ms }}ms</template>
                </el-table-column>
              </el-table>
            </template>
            <el-empty v-else description="上传多张图片后点击“开始批量增强”" />
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 2: 水下视频逐帧增强 -->
      <el-tab-pane label="水下视频逐帧增强（支持左右分屏对比）" name="video">
        <div class="two-col">
          <div class="config-col">
            <div class="sub-title">1. 选择水下视频源</div>
            <el-upload
              drag
              :auto-upload="false"
              :show-file-list="false"
              accept="video/*"
              :on-change="onVideoSelect"
            >
              <div style="padding: 10px 0">
                <div style="font-size: 26px">🎬</div>
                <div style="font-size: 13px; font-weight: 600; margin-top: 4px">
                  {{ videoFile ? videoFile.name : '拖拽 MP4/AVI/MOV 水下视频到此' }}
                </div>
              </div>
            </el-upload>

            <div v-if="sampleVideo" class="sample-video-card">
              <el-checkbox v-model="useSampleVideo" @change="onToggleSampleVideo">
                一键使用内置演示视频：{{ sampleVideo.name }}
              </el-checkbox>
              <div class="sample-video-desc">{{ sampleVideo.description }}</div>
            </div>

            <div class="sub-title" style="margin-top: 14px">2. 算法与输出模式</div>
            <el-select v-model="videoAlgo" style="width: 100%; margin-bottom: 12px">
              <el-option
                v-for="a in availableAlgos"
                :key="a.code"
                :label="a.recommended_for_video ? `${a.name}（推荐视频）` : a.name"
                :value="a.code"
              />
            </el-select>

            <el-radio-group v-model="videoMode" style="margin-bottom: 14px">
              <el-radio-button value="split">左右分屏对比视频</el-radio-button>
              <el-radio-button value="enhanced">纯增强结果视频</el-radio-button>
            </el-radio-group>

            <div class="btn-row">
              <el-button
                type="primary"
                :loading="videoSubmitting"
                :disabled="!videoFile && !useSampleVideo"
                @click="startVideo"
              >
                开始视频逐帧增强
              </el-button>
              <el-button
                v-if="videoTask && (videoTask.status === 'running' || videoTask.status === 'pending')"
                type="danger"
                plain
                @click="onCancelTask(videoTask.task_id)"
              >
                取消处理
              </el-button>
            </div>
          </div>

          <div class="result-col">
            <div class="sub-title">处理进度与视频播放预览</div>
            <template v-if="videoTask">
              <div class="progress-box">
                <div class="progress-head">
                  <span>
                    状态：<el-tag :type="statusTagType(videoTask.status)">{{ statusLabel(videoTask.status) }}</el-tag>
                  </span>
                  <span class="mono-num">
                    帧进度: {{ videoTask.completed_count }} / {{ videoTask.total_count }} ·
                    {{ videoTask.fps ? `${videoTask.fps.toFixed(1)} FPS` : '-' }} ·
                    {{ (videoTask.elapsed_ms / 1000).toFixed(1) }} s
                  </span>
                </div>
                <el-progress
                  :percentage="Math.round(videoTask.progress)"
                  :status="videoTask.status === 'completed' ? 'success' : videoTask.status === 'failed' ? 'exception' : undefined"
                  :stroke-width="12"
                />
                <div v-if="videoTask.error_msg" style="color: #dc2626; margin-top: 8px; font-size: 12px">
                  错误详情：{{ videoTask.error_msg }}
                </div>
              </div>

              <div v-if="videoTask.status === 'completed' && videoTask.output_media_url" class="video-player-wrap">
                <video :src="videoTask.output_media_url" controls autoplay loop muted class="video-el" />
                <div class="video-actions">
                  <div v-if="videoTask.items.length" class="mono-num" style="font-size: 12px; color: #334155">
                    关键帧质量评估：UIQM
                    {{ videoTask.items[0].metrics.uiqm_before.toFixed(3) }} →
                    <b>{{ videoTask.items[0].metrics.uiqm_after.toFixed(3) }}</b> · UCIQE
                    {{ videoTask.items[0].metrics.uciqe_before.toFixed(4) }} →
                    <b>{{ videoTask.items[0].metrics.uciqe_after.toFixed(4) }}</b>
                  </div>
                  <el-button type="success" size="small" @click="triggerDownload(videoTask.output_media_url!)">
                    下载增强 MP4 视频
                  </el-button>
                </div>
              </div>
            </template>
            <el-empty v-else description="勾选内置演示视频或上传水下视频后即可开始逐帧增强" />
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <DatasetPickerDialog
      v-model="batchPickerOpen"
      multiple
      @select-many="onBatchDatasetPicked"
    />
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage, type UploadFile, type UploadFiles } from 'element-plus'
import {
  cancelTask,
  createBatchTask,
  createVideoTask,
  fetchAlgorithms,
  fetchSamples,
  fetchTaskStatus,
} from '@/api/client'
import DatasetPickerDialog from '@/components/DatasetPickerDialog.vue'
import type { AlgorithmInfo, DatasetImageItem, SampleVideoInfo, TaskStatus } from '@/types/api'

const activeTab = ref('batch')
const availableAlgos = ref<AlgorithmInfo[]>([])
const sampleVideo = ref<SampleVideoInfo | null>(null)

// Batch state
const batchPickerOpen = ref(false)
const batchDatasetItems = ref<DatasetImageItem[]>([])
const batchFileList = ref<UploadFiles>([])
const batchFiles = ref<File[]>([])
const batchAlgo = ref('ancuti_fusion')
const batchAlpha = ref(1.0)
const batchSubmitting = ref(false)
const batchTask = ref<TaskStatus | null>(null)

// Video state
const videoFile = ref<File | null>(null)
const useSampleVideo = ref(true)
const videoAlgo = ref('clahe_wb')
const videoMode = ref<'split' | 'enhanced'>('split')
const videoSubmitting = ref(false)
const videoTask = ref<TaskStatus | null>(null)

const timers: Record<string, ReturnType<typeof setInterval>> = {}

function statusLabel(status: string): string {
  const map: Record<string, string> = {
    pending: '排队中',
    running: '处理中',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消',
  }
  return map[status] || status
}

function statusTagType(status: string): 'info' | 'primary' | 'success' | 'danger' | 'warning' {
  if (status === 'completed') return 'success'
  if (status === 'running') return 'primary'
  if (status === 'failed') return 'danger'
  if (status === 'cancelled') return 'warning'
  return 'info'
}

function onBatchFilesChange(_file: UploadFile, files: UploadFiles) {
  batchFileList.value = files
  batchFiles.value = files
    .map((f) => f.raw)
    .filter((r): r is NonNullable<typeof r> => Boolean(r))
}

function onVideoSelect(file: UploadFile) {
  if (file.raw) {
    videoFile.value = file.raw
    useSampleVideo.value = false
  }
}

function onToggleSampleVideo(val: unknown) {
  if (val) {
    videoFile.value = null
  }
}

function pollTask(taskId: string, kind: 'batch' | 'video') {
  if (timers[kind]) clearInterval(timers[kind])
  const tick = async () => {
    try {
      const st = await fetchTaskStatus(taskId)
      if (kind === 'batch') batchTask.value = st
      else videoTask.value = st
      if (['completed', 'failed', 'cancelled'].includes(st.status)) {
        clearInterval(timers[kind])
        delete timers[kind]
      }
    } catch {
      clearInterval(timers[kind])
      delete timers[kind]
    }
  }
  tick()
  timers[kind] = setInterval(tick, 900)
}

function onBatchDatasetPicked(items: DatasetImageItem[]) {
  const existing = new Map(
    batchDatasetItems.value.map((i) => [`${i.dataset_id}::${i.filename}`, i])
  )
  items.forEach((i) => existing.set(`${i.dataset_id}::${i.filename}`, i))
  batchDatasetItems.value = Array.from(existing.values())
}

async function startBatch() {
  if (batchFiles.value.length + batchDatasetItems.value.length === 0) return
  batchSubmitting.value = true
  try {
    const task = await createBatchTask({
      files: batchFiles.value,
      datasetItems: batchDatasetItems.value.map((i) => ({
        dataset_id: i.dataset_id,
        filename: i.filename,
      })),
      algorithmCode: batchAlgo.value,
      params: {},
      alpha: batchAlpha.value,
    })
    batchTask.value = task
    pollTask(task.task_id, 'batch')
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '创建批处理任务失败')
  } finally {
    batchSubmitting.value = false
  }
}

async function startVideo() {
  videoSubmitting.value = true
  try {
    const task = await createVideoTask({
      file: videoFile.value,
      useSampleVideo: useSampleVideo.value,
      algorithmCode: videoAlgo.value,
      params: {},
      alpha: 1.0,
      videoMode: videoMode.value,
    })
    videoTask.value = task
    pollTask(task.task_id, 'video')
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '创建视频任务失败')
  } finally {
    videoSubmitting.value = false
  }
}

async function onCancelTask(taskId: string) {
  try {
    await cancelTask(taskId)
    ElMessage.info('已发送取消指令')
  } catch {
    // ignore
  }
}

function triggerDownload(url: string) {
  const a = document.createElement('a')
  a.href = url
  a.download = ''
  a.click()
}

onMounted(async () => {
  const [algos, sampleData] = await Promise.all([fetchAlgorithms(true), fetchSamples()])
  availableAlgos.value = algos
  sampleVideo.value = sampleData.video
})

onBeforeUnmount(() => {
  Object.values(timers).forEach((t) => clearInterval(t))
})
</script>

<style scoped>
.mode-tabs {
  border-radius: 14px;
  overflow: hidden;
}

.two-col {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 22px;
  padding: 6px;
}

.sub-title {
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
  margin-bottom: 10px;
}

.slider-row {
  font-size: 12px;
  color: #475569;
  margin-bottom: 10px;
}

.picked-batch-box {
  margin-bottom: 10px;
  padding: 8px 10px;
  border-radius: 9px;
  background: #ecfeff;
  border: 1px solid #a5f3fc;
}

.picked-batch-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  font-weight: 600;
  color: #0369a1;
  margin-bottom: 6px;
}

.picked-thumbs {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  align-items: center;
}

.picked-thumbs img {
  width: 40px;
  height: 30px;
  object-fit: cover;
  border-radius: 4px;
  border: 1px solid #cbd5e1;
}

.more-badge {
  font-size: 11px;
  font-weight: 700;
  color: #0369a1;
  padding: 2px 6px;
  background: #cffafe;
  border-radius: 999px;
}

.btn-row {
  display: flex;
  gap: 10px;
}

.progress-box {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 14px;
}

.progress-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  font-size: 13px;
}

.thumb-pair {
  display: flex;
  align-items: center;
  gap: 6px;
}

.thumb-pair img {
  width: 50px;
  height: 36px;
  object-fit: cover;
  border-radius: 5px;
  border: 1px solid #e2e8f0;
}

.sample-video-card {
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 9px;
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  overflow: hidden;
}

.sample-video-card :deep(.el-checkbox) {
  height: auto;
  align-items: flex-start;
  white-space: normal;
  display: flex;
}

.sample-video-card :deep(.el-checkbox__input) {
  margin-top: 3px;
}

.sample-video-card :deep(.el-checkbox__label) {
  white-space: normal;
  line-height: 1.45;
}

.sample-video-desc {
  margin-top: 4px;
  font-size: 12px;
  color: #475569;
  line-height: 1.45;
}

.video-player-wrap {
  margin-top: 14px;
  background: #071426;
  border-radius: 12px;
  overflow: hidden;
}

.video-el {
  width: 100%;
  max-height: 420px;
  display: block;
}

.video-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  background: #f8fafc;
  border-top: 1px solid #e2e8f0;
}

@media (max-width: 1020px) {
  .two-col {
    grid-template-columns: 1fr;
  }
}
</style>
