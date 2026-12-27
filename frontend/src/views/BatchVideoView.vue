<template>
  <div class="batch-video">
    <div class="page-header">
      <div>
        <div class="page-title-group">
          <h1 class="page-title">批处理与水下视频增强</h1>
          <span class="page-code">// 03 ASYNC PIPELINE &amp; VIDEO STREAM</span>
        </div>
        <p class="page-subtitle">
          支持多图异步批处理并一键导出 ZIP + CSV 报表，以及水下视频逐帧增强与左右分屏 H.264 直播输出
        </p>
      </div>

      <div class="mode-switch">
        <button
          type="button"
          class="mode-btn"
          :class="{ active: activeTab === 'batch' }"
          @click="activeTab = 'batch'"
        >
          <span class="mono-num">01</span>
          <span>批量图像增强 (ZIP+CSV)</span>
        </button>
        <button
          type="button"
          class="mode-btn"
          :class="{ active: activeTab === 'video' }"
          @click="activeTab = 'video'"
        >
          <span class="mono-num">02</span>
          <span>水下视频逐帧增强 (H.264)</span>
        </button>
      </div>
    </div>

    <!-- 模式 1: 批量图像增强 -->
    <div v-show="activeTab === 'batch'" class="two-col">
      <div class="chamfer-panel config-col">
        <div class="tac-heading" style="margin-bottom: 10px">
          <span><span class="code-prefix">// 01</span>BATCH_INPUT 批量图像输入</span>
        </div>

        <button
          type="button"
          class="btn-ghost ds-pick-btn"
          @click="batchPickerOpen = true"
        >
          <el-icon><Collection /></el-icon>
          <span>从快捷测试库批量选图（已选 {{ batchDatasetItems.length }} 张）</span>
        </button>

        <div v-if="batchDatasetItems.length" class="picked-batch-box">
          <div class="picked-batch-head">
            <span class="mono-num">DATASET_QUEUE ({{ batchDatasetItems.length }})</span>
            <button type="button" class="clear-btn" @click="batchDatasetItems = []">清空</button>
          </div>
          <div class="picked-thumbs">
            <img
              v-for="item in batchDatasetItems.slice(0, 8)"
              :key="`${item.dataset_id}:${item.filename}`"
              :src="item.thumb_url"
              :title="item.filename"
              alt="thumb"
            />
            <span v-if="batchDatasetItems.length > 8" class="more-badge mono-num">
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
          <div class="drop-inner">
            <el-icon class="drop-icon"><UploadFilled /></el-icon>
            <div class="drop-title">拖拽本地多张图片到此（已选 {{ batchFiles.length }} 张）</div>
            <div class="drop-sub">支持与快捷测试库混合批量处理</div>
          </div>
        </el-upload>

        <div class="tac-heading" style="margin: 16px 0 8px">
          <span><span class="code-prefix">// 02</span>ENGINE_CONFIG 批处理算法</span>
        </div>

        <el-select v-model="batchAlgo" style="width: 100%; margin-bottom: 12px">
          <el-option v-for="a in availableAlgos" :key="a.code" :label="a.name" :value="a.code" />
        </el-select>

        <div class="slider-row">
          <div class="slider-head">
            <span>增强融合强度 α</span>
            <span class="mono-num slider-val">{{ batchAlpha.toFixed(2) }}</span>
          </div>
          <el-slider v-model="batchAlpha" :min="0" :max="1" :step="0.05" :show-tooltip="false" />
        </div>

        <div class="btn-row">
          <button
            type="button"
            class="btn-signal"
            style="flex: 1"
            :disabled="batchSubmitting || batchFiles.length + batchDatasetItems.length === 0"
            @click="startBatch"
          >
            <el-icon><CaretRight /></el-icon>
            <span>开始批量增强（共 {{ batchFiles.length + batchDatasetItems.length }} 张）</span>
          </button>
          <button
            v-if="batchTask && (batchTask.status === 'running' || batchTask.status === 'pending')"
            type="button"
            class="btn-ghost danger-btn"
            @click="onCancelTask(batchTask.task_id)"
          >
            取消
          </button>
        </div>
      </div>

      <div class="chamfer-panel result-col">
        <div class="tac-heading" style="margin-bottom: 12px">
          <span><span class="code-prefix">// 03</span>PIPELINE_OUTPUT 异步进度与结果明细</span>
        </div>

        <template v-if="batchTask">
          <div class="progress-box hatch-stripe">
            <div class="progress-head">
              <span class="status-pill mono-num" :class="batchTask.status">
                {{ statusLabel(batchTask.status) }}
              </span>
              <span class="mono-num progress-meta">
                {{ batchTask.completed_count }} / {{ batchTask.total_count }} 张 ·
                {{ (batchTask.elapsed_ms / 1000).toFixed(2) }} s
              </span>
            </div>
            <el-progress
              :percentage="Math.round(batchTask.progress)"
              :status="batchTask.status === 'completed' ? 'success' : batchTask.status === 'failed' ? 'exception' : undefined"
              :stroke-width="10"
            />
            <div v-if="batchTask.download_url" style="margin-top: 12px">
              <button
                type="button"
                class="btn-signal"
                @click="triggerDownload(batchTask.download_url!)"
              >
                <el-icon><Download /></el-icon>
                <span>下载结果压缩包 ZIP（含全部增强图 + metrics_report.csv）</span>
              </button>
            </div>
          </div>

          <el-table
            v-if="batchTask.items.length"
            :data="batchTask.items"
            size="small"
            border
            style="margin-top: 14px"
          >
            <el-table-column label="增强前后" width="132">
              <template #default="{ row }">
                <div class="thumb-pair">
                  <img :src="row.input_url" alt="in" />
                  <span>→</span>
                  <img :src="row.output_url" alt="out" />
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="original_filename" label="文件名" min-width="110" show-overflow-tooltip />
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
              <template #default="{ row }">
                <span class="mono-num">{{ row.infer_ms }}ms</span>
              </template>
            </el-table-column>
          </el-table>
        </template>

        <!-- SCADA 3 阶段管线待命引导（取代大面积空白） -->
        <div v-else class="scada-idle">
          <div class="scada-steps">
            <div class="scada-node">
              <span class="node-idx mono-num">STAGE 01</span>
              <div class="node-title">批量导入</div>
              <div class="node-desc">从快捷测试库多选或拖拽任意本地水下图片</div>
            </div>
            <div class="scada-arrow mono-num">──▶</div>
            <div class="scada-node">
              <span class="node-idx mono-num">STAGE 02</span>
              <div class="node-title">异步流水线增强</div>
              <div class="node-desc">逐张执行增强算法并实时统计 UIQM / UCIQE</div>
            </div>
            <div class="scada-arrow mono-num">──▶</div>
            <div class="scada-node">
              <span class="node-idx mono-num">STAGE 03</span>
              <div class="node-title">打包交付</div>
              <div class="node-desc">自动输出含全部增强图与 metrics_report.csv 的 ZIP</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 模式 2: 水下视频逐帧增强 -->
    <div v-show="activeTab === 'video'" class="two-col">
      <div class="chamfer-panel config-col">
        <div class="tac-heading" style="margin-bottom: 10px">
          <span><span class="code-prefix">// 01</span>VIDEO_SOURCE 水下视频源</span>
        </div>

        <el-upload
          drag
          :auto-upload="false"
          :show-file-list="false"
          accept="video/*"
          :on-change="onVideoSelect"
        >
          <div class="drop-inner">
            <el-icon class="drop-icon"><VideoCamera /></el-icon>
            <div class="drop-title">
              {{ videoFile ? videoFile.name : '拖拽 MP4 / AVI / MOV 水下视频到此' }}
            </div>
            <div class="drop-sub">内置 FFmpeg 自动转封装为浏览器流畅播放的 H.264 MP4</div>
          </div>
        </el-upload>

        <div v-if="sampleVideo" class="sample-video-card">
          <label class="video-sample-check">
            <input v-model="useSampleVideo" type="checkbox" @change="onToggleSampleVideo" />
            <span>一键使用内置演示视频：{{ sampleVideo.name }}</span>
          </label>
          <div class="sample-video-desc">{{ sampleVideo.description }}</div>
        </div>

        <div class="tac-heading" style="margin: 16px 0 8px">
          <span><span class="code-prefix">// 02</span>ENHANCE_MODE 算法与分屏模式</span>
        </div>

        <el-select v-model="videoAlgo" style="width: 100%; margin-bottom: 12px">
          <el-option
            v-for="a in availableAlgos"
            :key="a.code"
            :label="a.recommended_for_video ? `${a.name}（推荐实时视频）` : a.name"
            :value="a.code"
          />
        </el-select>

        <div class="video-mode-row">
          <button
            type="button"
            class="vmode-btn"
            :class="{ active: videoMode === 'split' }"
            @click="videoMode = 'split'"
          >
            左右分屏对比视频
          </button>
          <button
            type="button"
            class="vmode-btn"
            :class="{ active: videoMode === 'enhanced' }"
            @click="videoMode = 'enhanced'"
          >
            纯增强结果视频
          </button>
        </div>

        <div class="btn-row" style="margin-top: 14px">
          <button
            type="button"
            class="btn-signal"
            style="flex: 1"
            :disabled="videoSubmitting || (!videoFile && !useSampleVideo)"
            @click="startVideo"
          >
            <el-icon><CaretRight /></el-icon>
            <span>开始视频逐帧增强</span>
          </button>
          <button
            v-if="videoTask && (videoTask.status === 'running' || videoTask.status === 'pending')"
            type="button"
            class="btn-ghost danger-btn"
            @click="onCancelTask(videoTask.task_id)"
          >
            取消
          </button>
        </div>
      </div>

      <div class="chamfer-panel result-col">
        <div class="tac-heading" style="margin-bottom: 12px">
          <span><span class="code-prefix">// 03</span>NLE_MONITOR 视频处理遥测与回放</span>
        </div>

        <template v-if="videoTask">
          <div class="progress-box hatch-stripe">
            <div class="progress-head">
              <span class="status-pill mono-num" :class="videoTask.status">
                {{ statusLabel(videoTask.status) }}
              </span>
              <span class="mono-num progress-meta">
                FRAMES {{ videoTask.completed_count }} / {{ videoTask.total_count }} ·
                {{ videoTask.fps ? `${videoTask.fps.toFixed(1)} FPS` : '--' }} ·
                {{ (videoTask.elapsed_ms / 1000).toFixed(1) }} s
              </span>
            </div>
            <el-progress
              :percentage="Math.round(videoTask.progress)"
              :status="videoTask.status === 'completed' ? 'success' : videoTask.status === 'failed' ? 'exception' : undefined"
              :stroke-width="10"
            />
            <div v-if="videoTask.error_msg" style="color: var(--accent-warn); margin-top: 8px; font-size: 12px">
              错误详情：{{ videoTask.error_msg }}
            </div>
          </div>

          <div
            v-if="videoTask.status === 'completed' && videoTask.output_media_url"
            class="video-player-wrap"
          >
            <video :src="videoTask.output_media_url" controls autoplay loop muted class="video-el" />
            <div class="video-actions">
              <div v-if="videoTask.items.length" class="mono-num kf-metrics">
                关键帧评估：UIQM {{ videoTask.items[0].metrics.uiqm_before.toFixed(3) }} →
                <b>{{ videoTask.items[0].metrics.uiqm_after.toFixed(3) }}</b> · UCIQE
                {{ videoTask.items[0].metrics.uciqe_before.toFixed(4) }} →
                <b>{{ videoTask.items[0].metrics.uciqe_after.toFixed(4) }}</b>
              </div>
              <button
                type="button"
                class="btn-signal"
                @click="triggerDownload(videoTask.output_media_url!)"
              >
                <el-icon><Download /></el-icon>
                <span>下载增强 MP4</span>
              </button>
            </div>
          </div>
        </template>

        <div v-else class="scada-idle">
          <div class="scada-steps">
            <div class="scada-node">
              <span class="node-idx mono-num">STAGE 01</span>
              <div class="node-title">视频解帧</div>
              <div class="node-desc">OpenCV 逐帧解码水下视频流，支持内置 3 秒鱼群样例</div>
            </div>
            <div class="scada-arrow mono-num">──▶</div>
            <div class="scada-node">
              <span class="node-idx mono-num">STAGE 02</span>
              <div class="node-title">实时帧增强</div>
              <div class="node-desc">逐帧执行色彩复原并可选合成左原图/右增强分屏画面</div>
            </div>
            <div class="scada-arrow mono-num">──▶</div>
            <div class="scada-node">
              <span class="node-idx mono-num">STAGE 03</span>
              <div class="node-title">H.264 封装回放</div>
              <div class="node-desc">FFmpeg 输出浏览器直放 MP4 并抽检关键帧质量指标</div>
            </div>
          </div>
        </div>
      </div>
    </div>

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
import { CaretRight, Collection, Download, UploadFilled, VideoCamera } from '@element-plus/icons-vue'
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

const activeTab = ref<'batch' | 'video'>('batch')
const availableAlgos = ref<AlgorithmInfo[]>([])
const sampleVideo = ref<SampleVideoInfo | null>(null)

const batchPickerOpen = ref(false)
const batchDatasetItems = ref<DatasetImageItem[]>([])
const batchFileList = ref<UploadFiles>([])
const batchFiles = ref<File[]>([])
const batchAlgo = ref('ancuti_fusion')
const batchAlpha = ref(1.0)
const batchSubmitting = ref(false)
const batchTask = ref<TaskStatus | null>(null)

const videoFile = ref<File | null>(null)
const useSampleVideo = ref(true)
const videoAlgo = ref('clahe_wb')
const videoMode = ref<'split' | 'enhanced'>('split')
const videoSubmitting = ref(false)
const videoTask = ref<TaskStatus | null>(null)

const timers: Record<string, ReturnType<typeof setInterval>> = {}

function statusLabel(status: string): string {
  const map: Record<string, string> = {
    pending: 'QUEUED // 排队中',
    running: 'RUNNING // 处理中',
    completed: 'DONE // 已完成',
    failed: 'ERROR // 失败',
    cancelled: 'CANCELLED // 已取消',
  }
  return map[status] || status
}

function onBatchFilesChange(_file: UploadFile, files: UploadFiles) {
  batchFileList.value = files
  batchFiles.value = files
    .map((f) => f.raw)
    .filter((r): r is NonNullable<typeof r> => Boolean(r))
}

function onBatchDatasetPicked(items: DatasetImageItem[]) {
  const existing = new Map(
    batchDatasetItems.value.map((i) => [`${i.dataset_id}::${i.filename}`, i])
  )
  items.forEach((i) => existing.set(`${i.dataset_id}::${i.filename}`, i))
  batchDatasetItems.value = Array.from(existing.values())
}

function onVideoSelect(file: UploadFile) {
  if (file.raw) {
    videoFile.value = file.raw
    useSampleVideo.value = false
  }
}

function onToggleSampleVideo() {
  if (useSampleVideo.value) videoFile.value = null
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
.mode-switch {
  display: inline-flex;
  gap: 8px;
}

.mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 14px;
  background: var(--bg-panel);
  border: 1px solid var(--border-strong);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  clip-path: polygon(0 0, calc(100% - 8px) 0, 100% 8px, 100% 100%, 8px 100%, 0 calc(100% - 8px));
  transition: all 0.15s ease;
}

.mode-btn.active {
  background: var(--accent-signal);
  border-color: var(--accent-signal-border);
  color: var(--accent-signal-ink);
}

.ds-pick-btn {
  width: 100%;
  margin-bottom: 10px;
  border-color: var(--accent-sonar);
  color: var(--accent-sonar-strong);
  background: var(--accent-sonar-dim);
}

.two-col {
  display: grid;
  grid-template-columns: 370px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.config-col,
.result-col {
  padding: 16px 18px;
}

.drop-inner {
  padding: 10px 6px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.drop-icon {
  font-size: 26px;
  color: var(--accent-sonar);
}

.drop-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}

.drop-sub {
  font-size: 11px;
  color: var(--text-dim);
}

.picked-batch-box {
  margin-bottom: 10px;
  padding: 8px 10px;
  background: var(--bg-sub);
  border: 1px solid var(--accent-sonar);
}

.picked-batch-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11px;
  font-weight: 700;
  color: var(--accent-sonar-strong);
  margin-bottom: 6px;
}

.clear-btn {
  border: none;
  background: transparent;
  color: var(--accent-warn);
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}

.picked-thumbs {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  align-items: center;
}

.picked-thumbs img {
  width: 42px;
  height: 30px;
  object-fit: cover;
  border: 1px solid var(--border-strong);
}

.more-badge {
  font-size: 10px;
  font-weight: 800;
  color: var(--accent-signal-ink);
  padding: 2px 6px;
  background: var(--accent-signal);
}

.slider-row {
  background: var(--bg-sub);
  border: 1px solid var(--border-hairline);
  padding: 8px 12px 2px;
  margin-bottom: 14px;
}

.slider-head {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-main);
}

.slider-val {
  color: var(--accent-value-hl);
  font-weight: 700;
}

.btn-row {
  display: flex;
  gap: 8px;
}

.danger-btn {
  border-color: var(--accent-warn);
  color: var(--accent-warn);
}

.sample-video-card {
  margin-top: 12px;
  padding: 10px 12px;
  background: var(--bg-sub);
  border: 1px solid var(--border-strong);
}

.video-sample-check {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-main);
  cursor: pointer;
  line-height: 1.45;
}

.video-sample-check input {
  accent-color: var(--accent-sonar);
  margin-top: 3px;
}

.sample-video-desc {
  margin-top: 5px;
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.45;
}

.video-mode-row {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
}

.vmode-btn {
  padding: 8px 10px;
  background: var(--bg-sub);
  border: 1px solid var(--border-strong);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.vmode-btn.active {
  border-color: var(--accent-sonar);
  background: var(--accent-sonar-dim);
  color: var(--accent-sonar-strong);
}

.progress-box {
  border: 1px solid var(--border-hairline);
  padding: 14px;
  background-color: var(--bg-sub);
}

.progress-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  flex-wrap: wrap;
  gap: 8px;
}

.status-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  background: var(--bg-elevated);
  color: var(--text-secondary);
}

.status-pill.completed {
  background: var(--accent-gain-bg);
  color: var(--accent-gain);
}

.status-pill.running {
  background: var(--accent-sonar-dim);
  color: var(--accent-sonar-strong);
}

.status-pill.failed {
  background: var(--accent-warn-bg);
  color: var(--accent-warn);
}

.progress-meta {
  font-size: 12px;
  color: var(--text-secondary);
}

.thumb-pair {
  display: flex;
  align-items: center;
  gap: 5px;
}

.thumb-pair img {
  width: 48px;
  height: 34px;
  object-fit: cover;
  border: 1px solid var(--border-strong);
}

.video-player-wrap {
  margin-top: 14px;
  background: #0f172a;
  border: 1px solid var(--border-strong);
  overflow: hidden;
}

.video-el {
  width: 100%;
  max-height: 430px;
  display: block;
}

.video-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  background: var(--bg-sub);
  border-top: 1px solid var(--border-hairline);
}

.kf-metrics {
  font-size: 12px;
  color: var(--text-secondary);
}

.kf-metrics b {
  color: var(--accent-value-hl);
}

/* SCADA 待命 3 阶段示意 */
.scada-idle {
  padding: 36px 14px;
  border: 1px dashed var(--border-strong);
  background: var(--bg-sub);
}

.scada-steps {
  display: grid;
  grid-template-columns: 1fr auto 1fr auto 1fr;
  align-items: center;
  gap: 10px;
}

.scada-node {
  padding: 14px;
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  box-shadow: var(--panel-shadow);
  clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 10px 100%, 0 calc(100% - 10px));
}

.node-idx {
  font-size: 10px;
  font-weight: 700;
  color: var(--accent-sonar-strong);
  letter-spacing: 0.08em;
}

.node-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-main);
  margin: 5px 0 4px;
}

.node-desc {
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.scada-arrow {
  color: var(--accent-sonar);
  font-weight: 700;
  font-size: 12px;
}

@media (max-width: 1020px) {
  .two-col {
    grid-template-columns: 1fr;
  }
  .scada-steps {
    grid-template-columns: 1fr;
  }
  .scada-arrow {
    text-align: center;
    transform: rotate(90deg);
  }
}
</style>
