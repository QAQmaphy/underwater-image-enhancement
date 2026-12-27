<template>
  <div class="history-page">
    <div class="page-header">
      <div>
        <div class="page-title-group">
          <h1 class="page-title">实验档案与报表导出</h1>
          <span class="page-code">// 04 EXPERIMENT ARCHIVE &amp; TELEMETRY</span>
        </div>
        <p class="page-subtitle">
          本地 SQLite 实时归档所有单图、对比、批处理与视频任务，支持画廊/数据表双视图回看与一键导出 CSV 实验报表
        </p>
      </div>
      <div class="header-btns">
        <button type="button" class="btn-ghost" @click="loadHistory">
          <el-icon><Refresh /></el-icon>
          <span>刷新档案</span>
        </button>
        <button type="button" class="btn-signal" @click="exportCsv">
          <el-icon><Download /></el-icon>
          <span>EXPORT CSV // 导出全部指标报表</span>
        </button>
      </div>
    </div>

    <!-- 紧凑单行筛选与视图切换条 -->
    <div class="chamfer-panel filter-bar">
      <div class="filter-left">
        <el-select
          v-model="filters.task_type"
          placeholder="全部任务类型"
          clearable
          style="width: 140px"
          @change="onFilterChange"
        >
          <el-option label="单图增强" value="single" />
          <el-option label="多算法对比" value="compare" />
          <el-option label="批量图像" value="batch" />
          <el-option label="视频增强" value="video" />
        </el-select>

        <el-select
          v-model="filters.algorithm_code"
          placeholder="全部算法"
          clearable
          style="width: 195px"
          @change="onFilterChange"
        >
          <el-option v-for="a in algorithms" :key="a.code" :label="a.name" :value="a.code" />
        </el-select>

        <el-input
          v-model="filters.keyword"
          placeholder="按源文件名检索..."
          clearable
          style="width: 210px"
          @keyup.enter="onFilterChange"
          @clear="onFilterChange"
        />
        <button type="button" class="btn-ghost" @click="onFilterChange">检索</button>
      </div>

      <div class="view-toggle">
        <button
          type="button"
          class="vt-btn"
          :class="{ active: layoutMode === 'table' }"
          @click="layoutMode = 'table'"
        >
          精密数据表
        </button>
        <button
          type="button"
          class="vt-btn"
          :class="{ active: layoutMode === 'gallery' }"
          @click="layoutMode = 'gallery'"
        >
          胶片画廊
        </button>
      </div>
    </div>

    <!-- 精密数据表视图（彻底修复类型标签空白与列裁剪） -->
    <div v-if="layoutMode === 'table'" class="chamfer-panel table-wrap">
      <el-table v-loading="loading" :data="rows" size="small" style="width: 100%">
        <el-table-column label="对比预览" width="122">
          <template #default="{ row }">
            <div v-if="row.preview_input_url && row.preview_output_url" class="thumb-pair">
              <img :src="row.preview_input_url" alt="in" />
              <span>→</span>
              <img :src="row.preview_output_url" alt="out" />
            </div>
            <span v-else class="type-pill mono-num" :class="row.task_type">{{ typeShort(row.task_type) }}</span>
          </template>
        </el-table-column>

        <el-table-column label="任务类型" width="96">
          <template #default="{ row }">
            <span class="type-pill" :class="row.task_type">{{ typeLabel(row.task_type) }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="source_name" label="源名称" min-width="120" show-overflow-tooltip />
        <el-table-column prop="algorithm_name" label="算法" min-width="125" show-overflow-tooltip />

        <el-table-column label="平均 UIQM" width="118">
          <template #default="{ row }">
            <span v-if="row.avg_uiqm_after !== null" class="mono-num">
              {{ row.avg_uiqm_before?.toFixed(2) }}→<b style="color: var(--accent-sonar-strong)">{{ row.avg_uiqm_after?.toFixed(2) }}</b>
            </span>
            <span v-else class="mono-num" style="color: var(--text-dim)">--</span>
          </template>
        </el-table-column>

        <el-table-column label="平均 UCIQE" width="122">
          <template #default="{ row }">
            <span v-if="row.avg_uciqe_after !== null" class="mono-num">
              {{ row.avg_uciqe_before?.toFixed(3) }}→<b style="color: var(--accent-gain)">{{ row.avg_uciqe_after?.toFixed(3) }}</b>
            </span>
            <span v-else class="mono-num" style="color: var(--text-dim)">--</span>
          </template>
        </el-table-column>

        <el-table-column label="耗时" width="84">
          <template #default="{ row }">
            <span class="mono-num">{{ formatElapsed(row.elapsed_ms) }}</span>
          </template>
        </el-table-column>

        <el-table-column label="时间" width="145">
          <template #default="{ row }">
            <span class="mono-num" style="font-size: 11px; color: var(--text-secondary)">{{ formatTime(row.created_at) }}</span>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="104" align="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openDetail(row.task_id)">详情</el-button>
            <el-popconfirm title="确定删除这条记录及关联文件？" @confirm="onDelete(row.task_id)">
              <template #reference>
                <el-button size="small" type="danger" link>删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadHistory"
        />
      </div>
    </div>

    <!-- 胶片画廊视图 -->
    <div v-else v-loading="loading" class="gallery-wrap">
      <div class="gallery-grid">
        <div v-for="row in rows" :key="row.task_id" class="gallery-card" @click="openDetail(row.task_id)">
          <div class="gal-head">
            <span class="type-pill" :class="row.task_type">{{ typeLabel(row.task_type) }}</span>
            <span class="mono-num gal-ms">{{ formatElapsed(row.elapsed_ms) }}</span>
          </div>
          <div v-if="row.preview_input_url && row.preview_output_url" class="gal-media">
            <img :src="row.preview_input_url" alt="before" />
            <img :src="row.preview_output_url" alt="after" />
          </div>
          <div v-else class="gal-media gal-empty mono-num">{{ typeShort(row.task_type) }}</div>
          <div class="gal-body">
            <div class="gal-name" :title="row.source_name">{{ row.source_name }}</div>
            <div class="gal-algo">{{ row.algorithm_name }}</div>
            <div class="gal-metrics mono-num">
              <span v-if="row.avg_uiqm_after !== null">
                UIQM <b>{{ row.avg_uiqm_after.toFixed(2) }}</b>
              </span>
              <span v-if="row.avg_uciqe_after !== null">
                UCIQE <b>{{ row.avg_uciqe_after.toFixed(3) }}</b>
              </span>
              <span class="gal-time">{{ formatTime(row.created_at) }}</span>
            </div>
          </div>
        </div>
      </div>

      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadHistory"
        />
      </div>
    </div>

    <!-- 详情弹窗 -->
    <el-dialog
      v-model="detailOpen"
      :title="detailTask ? `ARCHIVE INSPECTOR // ${detailTask.source_name}` : '任务详情'"
      width="min(880px, 94vw)"
    >
      <div v-if="detailTask" class="detail-body">
        <div v-if="detailTask.task_type === 'video' && detailTask.output_media_url" style="margin-bottom: 16px">
          <video :src="detailTask.output_media_url" controls style="width: 100%; border: 1px solid var(--border-strong)" />
        </div>

        <div v-if="detailTask.items.length">
          <div style="height: 400px">
            <ImageSplitSlider
              :before-url="detailTask.items[0].input_url"
              :after-url="detailTask.items[0].output_url"
              :after-label="detailTask.items[0].algorithm_name"
            />
          </div>
          <div style="margin-top: 14px">
            <RgbHistogramChart
              :before="detailTask.items[0].metrics.histogram_before"
              :after="detailTask.items[0].metrics.histogram_after"
            />
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, Refresh } from '@element-plus/icons-vue'
import {
  deleteHistoryTask,
  fetchAlgorithms,
  fetchHistory,
  fetchHistoryDetail,
  getHistoryExportUrl,
} from '@/api/client'
import ImageSplitSlider from '@/components/ImageSplitSlider.vue'
import RgbHistogramChart from '@/components/RgbHistogramChart.vue'
import type { AlgorithmInfo, HistoryListItem, TaskStatus } from '@/types/api'

const algorithms = ref<AlgorithmInfo[]>([])
const rows = ref<HistoryListItem[]>([])
const loading = ref(false)
const layoutMode = ref<'table' | 'gallery'>('table')
const page = ref(1)
const pageSize = 12
const total = ref(0)

const filters = reactive({
  task_type: '',
  algorithm_code: '',
  keyword: '',
})

const detailOpen = ref(false)
const detailTask = ref<TaskStatus | null>(null)

function typeLabel(t: string): string {
  return ({ single: '单图增强', compare: '多算法对比', batch: '批量图像', video: '视频增强' }[t] || t)
}

function typeShort(t: string): string {
  return ({ single: 'SINGLE', compare: 'COMPARE', batch: 'BATCH', video: 'VIDEO' }[t] || t.toUpperCase())
}

function formatElapsed(ms: number): string {
  return ms >= 1000 ? `${(ms / 1000).toFixed(2)}s` : `${ms.toFixed(0)}ms`
}

function formatTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function loadHistory() {
  loading.value = true
  try {
    const res = await fetchHistory({
      page: page.value,
      page_size: pageSize,
      task_type: filters.task_type || undefined,
      algorithm_code: filters.algorithm_code || undefined,
      keyword: filters.keyword || undefined,
    })
    rows.value = res.items
    total.value = res.total
  } catch {
    ElMessage.error('加载历史记录失败')
  } finally {
    loading.value = false
  }
}

function onFilterChange() {
  page.value = 1
  loadHistory()
}

async function openDetail(taskId: string) {
  try {
    detailTask.value = await fetchHistoryDetail(taskId)
    detailOpen.value = true
  } catch {
    ElMessage.error('读取详情失败')
  }
}

async function onDelete(taskId: string) {
  try {
    await deleteHistoryTask(taskId)
    ElMessage.success('已删除历史记录')
    loadHistory()
  } catch {
    ElMessage.error('删除失败')
  }
}

function exportCsv() {
  window.open(getHistoryExportUrl(), '_blank')
}

onMounted(async () => {
  algorithms.value = await fetchAlgorithms(true)
  await loadHistory()
})
</script>

<style scoped>
.header-btns {
  display: flex;
  gap: 10px;
}

.filter-bar {
  padding: 12px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.filter-left {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}

.view-toggle {
  display: inline-flex;
  border: 1px solid var(--border-strong);
  background: var(--bg-sub);
}

.vt-btn {
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 700;
  padding: 6px 12px;
  cursor: pointer;
}

.vt-btn.active {
  background: var(--accent-sonar-dim);
  color: var(--accent-sonar-strong);
}

.table-wrap {
  padding: 14px;
}

.thumb-pair {
  display: flex;
  align-items: center;
  gap: 4px;
}

.thumb-pair img {
  width: 44px;
  height: 31px;
  object-fit: cover;
  border: 1px solid var(--border-strong);
}

/* 自定义三色系（冰川蓝 / 深墨 / 纸白）高对比度任务类型徽章 */
.type-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 2px 7px;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
  border: 1px solid transparent;
}

.type-pill.single {
  background: rgba(2, 132, 199, 0.1);
  border-color: rgba(2, 132, 199, 0.35);
  color: #0369a1;
}

.type-pill.compare {
  background: #0284c7;
  border-color: #0284c7;
  color: #ffffff;
}

.type-pill.batch {
  background: rgba(15, 23, 42, 0.07);
  border-color: rgba(15, 23, 42, 0.24);
  color: #0f172a;
}

.type-pill.video {
  background: #0f172a;
  border-color: #0f172a;
  color: #ffffff;
}

:global([data-theme='dark']) .type-pill.single {
  background: rgba(56, 189, 248, 0.14);
  border-color: rgba(56, 189, 248, 0.42);
  color: #7dd3fc;
}

:global([data-theme='dark']) .type-pill.compare {
  background: #0284c7;
  border-color: #38bdf8;
  color: #ffffff;
}

:global([data-theme='dark']) .type-pill.batch {
  background: rgba(247, 249, 252, 0.1);
  border-color: rgba(247, 249, 252, 0.28);
  color: #e2e8f0;
}

:global([data-theme='dark']) .type-pill.video {
  background: #f7f9fc;
  border-color: #f7f9fc;
  color: #0f172a;
}

.gallery-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
  gap: 14px;
}

.gallery-card {
  background: var(--bg-panel);
  border: 1px solid var(--border-hairline);
  box-shadow: var(--panel-shadow);
  cursor: pointer;
  overflow: hidden;
  transition: border-color 0.15s ease, transform 0.15s ease;
}

.gallery-card:hover {
  border-color: var(--accent-sonar);
  transform: translateY(-2px);
}

.gal-head {
  padding: 8px 10px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid var(--border-hairline);
}

.gal-ms {
  font-size: 11px;
  color: var(--text-secondary);
}

.gal-media {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2px;
  height: 120px;
  background: var(--bg-sub);
}

.gal-media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.gal-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-dim);
  background: var(--bg-sub);
  font-size: 12px;
}

.gal-body {
  padding: 10px;
}

.gal-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-main);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.gal-algo {
  font-size: 11px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.gal-metrics {
  margin-top: 8px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11px;
  color: var(--text-secondary);
  gap: 6px;
  flex-wrap: wrap;
}

.gal-metrics b {
  color: var(--accent-sonar-strong);
}

.gal-time {
  color: var(--text-dim);
  font-size: 10px;
}

.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
</style>
